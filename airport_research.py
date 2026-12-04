
import json
import re
import time
import html
import hashlib
import urllib.request

from pathlib import Path
from datetime import datetime, timezone

OUTPUT = Path("airport_output")
OUTPUT.mkdir(exist_ok=True)

API = "https://www.justice.gov/api/v1/press_releases.json"

MIN_YEAR = 2024
MAX_CASES = 20
MAX_PAGES = 80

AIRPORT = re.compile(
    r"\b(?:airports?|air passengers?|airport security|"
    r"airport customs|airport terminals?)\b",
    re.I
)

CATEGORIES = {
    "Drug trafficking": (
        r"\b(cocaine|heroin|methamphetamine|fentanyl|"
        r"narcotics|drug smuggling|drug trafficking)\b"
    ),
    "Currency smuggling": (
        r"\b(currency smuggling|bulk cash|"
        r"undeclared currency|undeclared cash)\b"
    ),
    "Airport crime": (
        r"\b(smuggling|fraud|theft|"
        r"false passport|forged passport)\b"
    )
}

LEGAL = re.compile(
    r"\b(arrested|charged|sentenced|convicted|"
    r"pleaded guilty|seized|indicted|apprehended)\b",
    re.I
)

EXCLUDED = re.compile(
    r"\b(child pornography|child predator|"
    r"sexual exploitation|sexual abuse)\b",
    re.I
)

cases = []
seen_urls = set()
seen_titles = set()


def clean(value):
    value = html.unescape(str(value or ""))
    value = re.sub(r"<[^>]+>", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def normalize(value):
    return re.sub(
        r"[^a-z0-9]+", " ", value.lower()
    ).strip()


def split_sentences(text):
    return re.split(r"(?<=[.!?])\s+", text)


def find_evidence(title, body):
    sentences = split_sentences(body)

    if AIRPORT.search(title):
        sentences.insert(0, title)

    for sentence in sentences:
        if not AIRPORT.search(sentence):
            continue

        if not LEGAL.search(sentence):
            continue

        for category, pattern in CATEGORIES.items():
            if re.search(pattern, sentence, re.I):
                return category, sentence

    return None, None


def find_airport(text):
    matches = re.findall(
        r"\b(?:[A-Z][A-Za-z.'-]*\s+){1,6}"
        r"(?:International\s+)?Airport\b",
        text
    )

    return matches[0].strip() if matches else None


def fetch(page):
    url = (
        f"{API}?pagesize=50&page={page}"
        "&sort=date&direction=DESC"
    )

    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "AirportCrimeFiles/3.0",
            "Accept": "application/json"
        }
    )

    for attempt in range(3):
        try:
            with urllib.request.urlopen(
                request, timeout=30
            ) as response:
                return json.load(response)

        except Exception:
            if attempt == 2:
                raise

            time.sleep(3 * (attempt + 1))


for page in range(MAX_PAGES):

    print(f"Searching page {page + 1}")

    data = fetch(page)
    results = data.get("results", [])

    if not results:
        break

    for item in results:

        title = clean(item.get("title"))
        body = clean(item.get("body"))
        link = str(item.get("url") or "").strip()

        if not title or not body or not link:
            continue

        if not link.startswith(
            "https://www.justice.gov/"
        ):
            continue

        try:
            date = datetime.fromtimestamp(
                int(item["date"]),
                tz=timezone.utc
            )
        except (ValueError, KeyError, TypeError):
            continue

        if date.year < MIN_YEAR:
            continue

        if EXCLUDED.search(title):
            continue

        category, evidence = find_evidence(
            title, body
        )

        if not category:
            continue

        title_key = normalize(title)

        if link in seen_urls:
            continue

        if title_key in seen_titles:
            continue

        seen_urls.add(link)
        seen_titles.add(title_key)

        case_id = hashlib.sha256(
            title_key.encode("utf-8")
        ).hexdigest()[:16]

        cases.append({
            "case_id": case_id,
            "title": title,
            "category": category,
            "date": date.strftime("%Y-%m-%d"),
            "source": "US Department of Justice",
            "url": link,
            "airport": find_airport(evidence),
            "airport_evidence": evidence,
            "source_text": body,
            "footage_verified": False,
            "license_verified": False,
            "fact_review_required": True,
            "approved_for_publish": False
        })

        print(f"FOUND: {title}")
        print(f"AIRPORT EVIDENCE: {evidence}")

        if len(cases) >= MAX_CASES:
            break

    if len(cases) >= MAX_CASES:
        break

    time.sleep(0.5)

report = {
    "channel": "Airport Crime Files",
    "version": "3.0",
    "generated_at": datetime.now(
        timezone.utc
    ).isoformat(),
    "total_cases": len(cases),
    "cases": cases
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
print(f"Airport candidate cases: {len(cases)}")
print(f"Report saved: {path}")
print("Research completed")
print("Manual verification required")
print("Automatic publishing disabled")

if not cases:
    raise RuntimeError(
        "No qualifying airport cases found"
    )
