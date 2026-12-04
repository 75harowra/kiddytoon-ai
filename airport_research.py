import json
import re
import hashlib
import requests
import feedparser
from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import urlparse
from html.parser import HTMLParser

OUT = Path("airport_output")
OUT.mkdir(exist_ok=True)

VERSION = "5.0 Global"
cases = []
errors = []
seen = set()

session = requests.Session()
session.headers["User-Agent"] = "Mozilla/5.0"

SOURCES = {
    "europol.europa.eu": "Europol",
    "nationalcrimeagency.gov.uk": "UK NCA",
    "justice.gov": "US Department of Justice",
    "politiadefrontiera.ro": "Romanian Border Police",
    "douane.gouv.fr": "French Customs",
    "zoll.de": "German Customs",
    "politie.nl": "Dutch Police",
    "afp.gov.au": "Australian Federal Police"
}

class Parser(HTMLParser):

    def __init__(self):
        super().__init__()
        self.parts = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "nav"):
            self.skip += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style", "nav"):
            self.skip = max(0, self.skip - 1)

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def add_case(title, body, url, date, source):

    if not re.search(
        r"airport|aeroport|aéroport|flughafen|luchthaven",
        body, re.I
    ):
        return

    if not re.search(
        r"arrest|sentenc|convict|charg|seiz|"
        r"smuggl|fraud|theft|trafic|confisc",
        title + " " + body, re.I
    ):
        return

    key = hashlib.sha256(
        url.encode()
    ).hexdigest()[:16]

    if key in seen:
        return

    seen.add(key)

    cases.append({
        "case_id": key,
        "title": title,
        "source": source,
        "url": url,
        "date": date,
        "date_type": "source_report_date",
        "region": (
            "United States"
            if "justice.gov" in urlparse(url).hostname
            else "International"
        ),
        "category": "Airport crime",
        "airport": None,
        "source_text": body[:30000],
        "fact_review_required": True,
        "footage_verified": False,
        "license_verified": False,
        "approved_for_publish": False
    })

    print("FOUND:", title)


def read_article(url, title, source, date):

    response = session.get(url, timeout=20)
    response.raise_for_status()

    host = urlparse(response.url).hostname or ""

    if not any(
        host == d or host.endswith("." + d)
        for d in SOURCES
    ):
        return

    parser = Parser()
    parser.feed(response.text)

    body = " ".join(
        " ".join(parser.parts).split()
    )

    add_case(
        title, body, response.url, date, source
    )


# Direct official reports for initial testing

BASE = "https://www.nationalcrimeagency.gov.uk/news/"

SEEDS = [
    (
        BASE + "drugs-trafficker-jailed-for-cocaine-airport-plots",
        "Manchester Airport investigation",
        "UK NCA",
        "2026-06-17"
    ),
    (
        BASE + "mother-and-son-sentenced-after-attempting-to-smuggle-14-kilos-of-cocaine",
        "Manchester Airport court case",
        "UK NCA",
        "2026-03-12"
    ),
    (
        BASE + "father-and-son-smuggled-cannabis-on-flight-from-thailand",
        "Heathrow Airport court case",
        "UK NCA",
        None
    ),
    (
        "https://www.europol.europa.eu/media-press/newsroom/news/cannabis-smuggling-north-america-and-thailand-europe-europol-highlights-growing-threat",
        "Brussels Airport investigation",
        "Europol",
        None
    )
]

for url, title, source, date in SEEDS:

    try:
        read_article(url, title, source, date)

    except Exception as error:
        errors.append(str(error))
        print("SOURCE ERROR:", error)


# US Department of Justice

for page in range(20):

    if len(cases) >= 20:
        break

    try:
        response = session.get(
            "https://www.justice.gov/api/v1/press_releases.json",
            params={
                "pagesize": 50,
                "page": page,
                "sort": "date",
                "direction": "DESC"
            },
            timeout=20
        )

        response.raise_for_status()

        results = response.json().get("results", [])

        if not results:
            break

        for item in results:

            title = item.get("title") or ""
            body = item.get("body") or ""
            url = item.get("url") or ""

            host = urlparse(url).hostname or ""

            if not (
                host == "justice.gov"
                or host.endswith(".justice.gov")
            ):
                continue

            try:
                date = datetime.fromtimestamp(
                    int(item["date"]),
                    tz=timezone.utc
                ).strftime("%Y-%m-%d")
            except Exception:
                date = None

            body = re.sub(r"<[^>]+>", " ", body)

            add_case(
                title, body, url, date,
                "US Department of Justice"
            )

    except Exception as error:
        errors.append(str(error))
        print("DOJ ERROR:", error)
        break


# International news discovery

for domain, source in SOURCES.items():

    if len(cases) >= 30:
        break

    try:
        response = session.get(
            "https://news.google.com/rss/search",
            params={
                "q": f"airport crime site:{domain}",
                "hl": "en",
                "gl": "GB",
                "ceid": "GB:en"
            },
            timeout=15
        )

        response.raise_for_status()

        feed = feedparser.parse(response.content)

        for entry in feed.entries[:5]:

            print("CANDIDATE:", entry.title)

            url = entry.get("link", "")
            host = urlparse(url).hostname or ""

            if host == domain or host.endswith("." + domain):

                try:
                    read_article(
                        url,
                        entry.title,
                        source,
                        None
                    )
                except Exception as error:
                    errors.append(str(error))

    except Exception as error:
        errors.append(str(error))


report = {
    "channel": "Airport Crime Files",
    "version": VERSION,
    "generated_at": datetime.now(
        timezone.utc
    ).isoformat(),
    "total_cases": len(cases),
    "source_errors": errors,
    "cases": cases
}

(OUT / "airport_cases.json").write_text(
    json.dumps(
        report,
        indent=2,
        ensure_ascii=False
    ),
    encoding="utf-8"
)

print("TOTAL CASES:", len(cases))
print("SOURCE ERRORS:", len(errors))
print("Manual review required")

if not cases:
    raise RuntimeError("No official cases found")
