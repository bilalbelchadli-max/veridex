
import json
import os
import ssl
from datetime import datetime, timezone
from urllib.request import Request, urlopen
from urllib.parse import quote

import certifi

DATA_FILE = "data/opportunities.json"

SOURCES = [
    {
        "name": "HAICOP - Tunisia Public Tenders",
        "url": "https://www.marchespublics.gov.tn/ar/طلبات-العروض"
    },
    {
        "name": "CEPEX - Tunisia Export",
        "url": "https://www.cepex.nat.tn/tunisia-export"
    }
]

SSL_CONTEXT = ssl.create_default_context(
    cafile=certifi.where()
)


def check_source(source):
    checked_at = datetime.now(
        timezone.utc
    ).isoformat()

    safe_url = quote(
        source["url"],
        safe=":/?&=%#"
    )

    request = Request(
        safe_url,
        headers={
            "User-Agent": "Mozilla/5.0 VERIDEX/1.0",
            "Accept": "text/html,application/xhtml+xml"
        }
    )

    try:
        with urlopen(
            request,
            timeout=30,
            context=SSL_CONTEXT
        ) as response:

            status_code = response.status

            return {
                "name": source["name"],
                "url": source["url"],
                "status": (
                    "reachable"
                    if 200 <= status_code < 300
                    else "http_error"
                ),
                "http_code": status_code,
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
            "last_updated": None,
            "opportunities": []
        }

    if not isinstance(data, dict):
        raise ValueError("Invalid database format")

    if not isinstance(data.get("opportunities"), list):
        raise ValueError("Invalid opportunities data")

    results = [
        check_source(source)
        for source in SOURCES
    ]

    data["source_checks"] = results
    data["last_checked_utc"] = datetime.now(
        timezone.utc
    ).isoformat()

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

    print("VERIDEX source checks completed.")

    for result in results:
        print(
            result["name"],
            result["status"],
            result.get(
                "http_code",
                result.get("error", "")
            )
        )

    print(
        "Existing opportunities preserved:",
        len(data["opportunities"])
    )


if __name__ == "__main__":
    main()
