
import json
import re
import time
import html
import hashlib
import requests

from html.parser import HTMLParser
from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import urlparse

OUTPUT = Path("airport_output")
OUTPUT.mkdir(exist_ok=True)

MIN_YEAR = 2024
MAX_CASES = 30
MAX_PAGES = 30

DOJ_API = (
    "https://www.justice.gov/api/v1/"
    "press_releases.json"
)

GDELT_API = (
    "https://api.gdeltproject.org/api/v2/doc/doc"
)

SOURCES = {
    "europol.europa.eu": "Europol",
    "interpol.int": "Interpol",
    "nationalcrimeagency.gov.uk": "UK NCA",
    "cps.gov.uk": "UK Crown Prosecution Service",
    "eppo.europa.eu": "European Public Prosecutor",
    "politiadefrontiera.ro": "Romanian Border Police",
    "douane.gouv.fr": "French Customs",
    "zoll.de": "German Customs",
    "politie.nl": "Dutch Police",
    "guardiacivil.es": "Spanish Civil Guard",
    "gdf.gov.it": "Italian Financial Police",
    "cbp.gov": "US Customs and Border Protection",
    "afp.gov.au": "Australian Federal Police",
    "cbsa-asfc.gc.ca": "Canadian Border Services"
}

AIRPORT = re.compile(
    r"\b(airports?|aeroport\w*|aéroport\w*|"
    r"flughafen|flughäfen|aeropuerto\w*|"
    r"luchthaven\w*|schiphol|heathrow)\b",
    re.I
)

CATEGORIES = {
    "Drug trafficking": (
        r"cocaine|heroin|fentanyl|narcotics|"
        r"drug trafficking|drug smuggling|"
        r"cocain|kokain|droguri|drogue|droga"
    ),
    "Currency smuggling": (
        r"currency smuggling|undeclared cash|"
        r"undeclared currency|bulk cash|"
        r"bargeld|argent liquide|numerar"
    ),
    "Document fraud": (
        r"forged passport|fake passport|"
        r"false passport|document fraud|"
        r"pașaport fals|faux passeport"
    ),
    "Airport crime": (
        r"smuggling|fraud|theft|robbery|"
        r"contraband|schmuggel|contrebande|"
        r"contrabando|trafic|furt"
    )
}

LEGAL = re.compile(
    r"arrested|charged|sentenced|convicted|"
    r"seized|indicted|detained|apprehended|"
    r"pleaded guilty|arrestation|saisie|"
    r"festgenommen|beschlagnahmt|"
    r"detenido|incautado|reținut|"
    r"arestat|confiscat|arrestato|"
    r"aangehouden|in beslag",
    re.I
)

EXCLUDED = re.compile(
    r"child pornography|sexual exploitation|"
    r"sexual abuse|child predator",
    re.I
)

session = requests.Session()
session.headers.update({
    "User-Agent": "AirportCrimeFiles/4.0"
})

cases = []
seen = set()
errors = []


class PageText(HTMLParser):

    def __init__(self):
        super().__init__()
        self.parts = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"):
            self.skip += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript"):
            self.skip = max(0, self.skip - 1)

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def clean(value):
    value = html.unescape(str(value or ""))
    value = re.sub(r"<[^>]+>", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def get(url, params=None):
    response = session.get(
        url,
        params=params,
        timeout=25
    )
    response.raise_for_status()
    return response


def official(url, domain):
    host = urlparse(url).hostname or ""

    return (
        url.startswith("https://")
        and (
            host == domain
            or host.endswith("." + domain)
        )
    )


def evidence_from(title, body):
    sentences = re.split(
        r"(?<=[.!?])\s+",
        body
    )

    sentences.insert(0, title)

    for sentence in sentences:

        if not AIRPORT.search(sentence):
            continue

        if not LEGAL.search(sentence):
            continue

        for category, pattern in CATEGORIES.items():

            if re.search(pattern, sentence, re.I):
                return category, sentence[:1500]

    return None, None


def add_case(
    title, body, url, date,
    source, region, date_type
):
    title = clean(title)
    body = clean(body)

    if not title or not body:
        return

    if EXCLUDED.search(title):
        return

    if date.year < MIN_YEAR:
        return

    category, evidence = evidence_from(
        title, body
    )

    if not category:
        return

    key = re.sub(
        r"\W+", " ", title.lower()
    ).strip()

    if key in seen or url in seen:
        return

    seen.add(key)
    seen.add(url)

    case_id = hashlib.sha256(
        key.encode("utf-8")
    ).hexdigest()[:16]

    cases.append({
        "case_id": case_id,
        "title": title,
        "category": category,
        "date": date.strftime("%Y-%m-%d"),
        "date_type": date_type,
        "source": source,
        "region": region,
        "url": url,
        "airport": None,
        "airport_evidence": evidence,
        "source_text": body[:30000],
        "footage_verified": False,
        "license_verified": False,
        "fact_review_required": True,
        "approved_for_publish": False
    })

    print(f"FOUND [{source}]: {title}")


def search_usa():

    start = len(cases)

    for page in range(MAX_PAGES):

        try:
            data = get(
                DOJ_API,
                {
                    "pagesize": 50,
                    "page": page,
                    "sort": "date",
                    "direction": "DESC"
                }
            ).json()

            results = data.get("results", [])

            if not results:
                break

            for item in results:

                try:
                    url = item.get("url", "")

                    if not official(url, "justice.gov"):
                        continue

                    date = datetime.fromtimestamp(
                        int(item["date"]),
                        tz=timezone.utc
                    )

                    add_case(
                        item.get("title"),
                        item.get("body"),
                        url,
                        date,
                        "US Department of Justice",
                        "United States",
                        "official_publication"
                    )

                except Exception:
                    continue

                if len(cases) - start >= 10:
                    return

            time.sleep(0.5)

        except Exception as error:
            errors.append({
                "source": "US DOJ",
                "error": str(error)
            })
            break


def search_global():

    for domain, source in SOURCES.items():

        if len(cases) >= MAX_CASES:
            break

        print(f"Searching: {source}")

        try:
            data = get(
                GDELT_API,
                {
                    "query": (
                        "(airport OR aeroport OR "
                        "aéroport OR flughafen OR "
                        "aeropuerto OR luchthaven) "
                        f"domain:{domain}"
                    ),
                    "mode": "ArtList",
                    "format": "json",
                    "maxrecords": 20,
                    "timespan": "3months",
                    "sort": "DateDesc"
                }
            ).json()

            articles = data.get("articles", [])

            for article in articles[:8]:

                if len(cases) >= MAX_CASES:
                    break

                try:
                    url = article.get("url", "")

                    if not official(url, domain):
                        continue

                    if url in seen:
                        continue

                    date = datetime.strptime(
                        article["seendate"],
                        "%Y%m%dT%H%M%SZ"
                    ).replace(tzinfo=timezone.utc)

                    response = get(url)

                    if not official(response.url, domain):
                        continue

                    parser = PageText()
                    parser.feed(response.text)

                    body = clean(
                        " ".join(parser.parts)
                    )

                    add_case(
                        article.get("title"),
                        body,
                        response.url,
                        date,
                        source,
                        "International",
                        "discovery_date"
                    )

                except Exception as error:
                    print(f"Article skipped: {error}")

        except Exception as error:
            errors.append({
                "source": source,
                "error": str(error)
            })

            print(f"Source unavailable: {source}")

        time.sleep(5)


search_usa()
search_global()

cases.sort(
    key=lambda case: case["date"],
    reverse=True
)

report = {
    "channel": "Airport Crime Files",
    "version": "4.0 Global",
    "generated_at": datetime.now(
        timezone.utc
    ).isoformat(),
    "total_cases": len(cases),
    "source_errors": errors,
    "cases": cases[:MAX_CASES]
}

path = OUTPUT / "airport_cases.json"

path.write_text(
    json.dumps(
        report,
        indent=2,
        ensure_ascii=False
    ),
    encoding="utf-8"
)

print("=" * 50)
print(f"Total cases: {len(cases)}")
print(f"Report saved: {path}")
print(f"Source errors: {len(errors)}")
print("Global research completed")
print("Manual verification required")
print("Automatic publishing disabled")

if not cases:
    raise RuntimeError(
        "No qualifying airport cases found"
    )
