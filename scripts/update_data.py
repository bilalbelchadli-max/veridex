
import json
import os
import re
import ssl
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.request import Request, urlopen
from urllib.parse import quote

import certifi

DATA_FILE = "data/opportunities.json"

TENDER_ID = "Tender-105436"

TENDER_URL = (
    "https://www.marchespublics.gov.tn/ar/"
    "طلبات-العروض/" + TENDER_ID
)

LIST_URL = (
    "https://www.marchespublics.gov.tn/ar/طلبات-العروض"
)

SOURCES = [
    {
        "name": "HAICOP - Tunisia Public Tenders",
        "url": LIST_URL
    },
    {
        "name": "CEPEX - Tunisia Export",
        "url": "https://www.cepex.nat.tn/tunisia-export"
    }
]

SSL_CONTEXT = ssl.create_default_context(
    cafile=certifi.where()
)


class TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_data(self, data):
        value = " ".join(data.split())
        if value:
            self.parts.append(value)


def fetch_page(url):
    request = Request(
        quote(url, safe=":/?&=%#"),
        headers={
            "User-Agent": "Mozilla/5.0 VERIDEX/1.0",
            "Accept": "text/html,application/xhtml+xml"
        }
    )

    with urlopen(
        request,
        timeout=40,
        context=SSL_CONTEXT
    ) as response:
        if response.status != 200:
            raise RuntimeError(
                "HTTP status: " + str(response.status)
            )

        html = response.read().decode(
            response.headers.get_content_charset() or "utf-8",
            errors="replace"
        )

    parser = TextExtractor()
    parser.feed(html)

    return parser.parts


def find_value(parts, marker):
    for index, part in enumerate(parts):
        if marker in part:
            value = part.split(marker, 1)[1].strip()
            value = value.lstrip(" :：")

            if value:
                return value

            if index + 1 < len(parts):
                return parts[index + 1]

    return None


def extract_tender(parts):
    joined = "\n".join(parts)

    if TENDER_ID not in joined:
        raise ValueError(
            "Tender ID not found in official page"
        )

    title = find_value(parts, "الموضوع")
    buyer = find_value(parts, "المشتري العمومي")
    publication = find_value(parts, "تاريخ النشر")
    status = find_value(parts, "الوضعيـة")
    procedure = find_value(parts, "طريقة الإبرام")
    financing = find_value(parts, "طريقة التمويل")
    category = find_value(parts, "طبيعة الطلب العمومي")
    deadline = find_value(parts, "آخر أجل لقبول العروض")

    if not title or not buyer or not deadline:
        raise ValueError(
            "Required tender fields could not be extracted"
        )

    lots = []
    current_lot = None

    for index, part in enumerate(parts):
        match = re.search(r"القسط\s*(\d+)", part)

        if match:
            if current_lot:
                lots.append(current_lot)

            current_lot = {
                "number": int(match.group(1)),
                "title": None,
                "location": None,
                "guarantee_tnd": None
            }

        elif current_lot and "الموضوع" in part:
            value = part.split("الموضوع", 1)[1].strip()
            if value:
                current_lot["title"] = value
            elif index + 1 < len(parts):
                current_lot["title"] = parts[index + 1]

        elif current_lot and "مكان التنفيذ" in part:
            location_match = re.search(
                r"مكان التنفيذ\s*:\s*(.*?)\s+مبلغ الضمان",
                part
            )
            guarantee_match = re.search(
                r"مبلغ الضمان الوقتي.*?:\s*([\d.,]+)",
                part
            )

            if location_match:
                current_lot["location"] = (
                    location_match.group(1).strip()
                )

            if guarantee_match:
                current_lot["guarantee_tnd"] = float(
                    guarantee_match.group(1).replace(",", ".")
                )

    if current_lot:
        lots.append(current_lot)

    return {
        "id": TENDER_ID,
        "country": "Tunisia",
        "source": "HAICOP",
        "source_url": TENDER_URL,
        "title": title,
        "buyer": buyer,
        "publication_date": publication,
        "status": status,
        "procedure": procedure,
        "financing": financing,
        "category": category,
        "deadline": deadline,
        "lots": lots,
        "verified_at": datetime.now(
            timezone.utc
        ).isoformat()
    }


def check_source(source):
    checked_at = datetime.now(
        timezone.utc
    ).isoformat()

    try:
        request = Request(
            quote(source["url"], safe=":/?&=%#"),
            headers={
                "User-Agent": "Mozilla/5.0 VERIDEX/1.0"
            }
        )

        with urlopen(
            request,
            timeout=30,
            context=SSL_CONTEXT
        ) as response:
            return {
                "name": source["name"],
                "url": source["url"],
                "status": (
                    "reachable"
                    if 200 <= response.status < 300
                    else "http_error"
                ),
                "http_code": response.status,
                "checked_at": checked_at
            }

    except Exception as error:
        return {
            "name": source["name"],
            "url": source["url"],
            "status": "unavailable",
            "error": str(error)[:300],
            "checked_at": checked_at
        }


def main():
    os.makedirs("data", exist_ok=True)

    if os.path.exists(DATA_FILE):
        with open(
            DATA_FILE,
            "r",
            encoding="utf-8"
        ) as file:
            data = json.load(file)
    else:
        data = {
            "version": "1.0",
            "country": "Tunisia",
            "opportunities": []
        }

    if not isinstance(data, dict):
        raise ValueError("Invalid database format")

    if not isinstance(data.get("opportunities"), list):
        raise ValueError("Invalid opportunities data")

    print("Fetching official HAICOP tender...")

    parts = fetch_page(TENDER_URL)
    tender = extract_tender(parts)

    opportunities = data["opportunities"]

    existing_index = next(
        (
            index
            for index, item in enumerate(opportunities)
            if item.get("id") == TENDER_ID
        ),
        None
    )

    if existing_index is None:
        opportunities.append(tender)
        print("New tender added:", TENDER_ID)
    else:
        opportunities[existing_index] = tender
        print("Existing tender updated:", TENDER_ID)

    data["source_checks"] = [
        check_source(source)
        for source in SOURCES
    ]

    data["last_updated"] = datetime.now(
        timezone.utc
    ).isoformat()

    data["last_checked_utc"] = data["last_updated"]

    with open(
        DATA_FILE,
        "w",
        encoding="utf-8"
    ) as file:
        json.dump(
            data,
            file,
            ensure_ascii=False,
            indent=2
        )

    print("VERIDEX extraction completed.")
    print("Tender:", tender["id"])
    print("Title:", tender["title"])
    print("Buyer:", tender["buyer"])
    print("Lots extracted:", len(tender["lots"]))
    print("Total opportunities:", len(opportunities))


if __name__ == "__main__":
    main()
