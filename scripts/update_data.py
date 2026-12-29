
import json
import os
from datetime import datetime, timezone
from urllib.request import Request, urlopen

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


def check_source(source):
    request = Request(
        source["url"],
        headers={"User-Agent": "VERIDEX/1.0"}
    )

    try:
        with urlopen(request, timeout=25) as response:
            status = response.status
            content = response.read(50000).decode(
                "utf-8", errors="replace"
            )

            return {
                "name": source["name"],
                "url": source["url"],
                "status": "reachable" if status == 200 else "error",
                "http_code": status,
                "checked_at": datetime.now(
                    timezone.utc
                ).isoformat()
            }

    except Exception as error:
        return {
            "name": source["name"],
            "url": source["url"],
            "status": "unavailable",
            "error": str(error)[:300],
            "checked_at": datetime.now(
                timezone.utc
            ).isoformat()
        }


def main():
    os.makedirs("data", exist_ok=True)

    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)
    else:
        data = {
            "version": "1.0",
            "country": "Tunisia",
            "opportunities": []
        }

    if not isinstance(data.get("opportunities"), list):
        raise ValueError("Invalid opportunities data")

    results = [check_source(source) for source in SOURCES]

    data["source_checks"] = results
    data["last_checked_utc"] = datetime.now(
        timezone.utc
    ).isoformat()

    with open(DATA_FILE, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)

    print("VERIDEX source checks completed.")

    for result in results:
        print(result["name"], result["status"])

    print("Existing opportunities preserved:", 
          len(data["opportunities"]))


if __name__ == "__main__":
    main()
