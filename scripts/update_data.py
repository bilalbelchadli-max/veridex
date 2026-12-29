
import json
import re
import ssl
from html.parser import HTMLParser
from urllib.request import Request, urlopen
from urllib.parse import quote
from datetime import datetime, timezone

import certifi

URL = (
    "https://www.marchespublics.gov.tn/ar/"
    "طلبات-العروض?keywords=أشغال"
)

SSL_CONTEXT = ssl.create_default_context(
    cafile=certifi.where()
)


class PageInspector(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.forms = []
        self.inputs = []
        self.selects = []
        self.scripts = []
        self.links = []
        self.current_form = None
        self.current_select = None
        self.current_link = None
        self.current_script = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)

        if tag == "form":
            self.current_form = {
                "attributes": a,
                "inputs": [],
                "selects": []
            }
            self.forms.append(self.current_form)

        elif tag == "input":
            item = a
            self.inputs.append(item)
            if self.current_form is not None:
                self.current_form["inputs"].append(item)

        elif tag == "select":
            self.current_select = {
                "attributes": a,
                "options": []
            }
            self.selects.append(self.current_select)
            if self.current_form is not None:
                self.current_form["selects"].append(
                    self.current_select
                )

        elif tag == "option" and self.current_select is not None:
            self.current_select["options"].append(a)

        elif tag == "a":
            self.current_link = {
                "attributes": a,
                "text": ""
            }

        elif tag == "script":
            self.current_script = a

    def handle_data(self, data):
        value = " ".join(data.split())

        if not value:
            return

        if self.current_link is not None:
            self.current_link["text"] += " " + value

    def handle_endtag(self, tag):
        if tag == "form":
            self.current_form = None

        elif tag == "select":
            self.current_select = None

        elif tag == "a":
            if self.current_link is not None:
                self.links.append(self.current_link)
                self.current_link = None

        elif tag == "script":
            if self.current_script is not None:
                self.scripts.append(self.current_script)
                self.current_script = None


def fetch_html(url):
    request = Request(
        quote(url, safe=":/?&=%#"),
        headers={
            "User-Agent": "Mozilla/5.0 VERIDEX/1.0",
            "Accept": "text/html,application/xhtml+xml",
            "Accept-Language": "ar,en-US;q=0.9,en;q=0.8"
        }
    )

    with urlopen(
        request,
        timeout=45,
        context=SSL_CONTEXT
    ) as response:
        print("HTTP STATUS:", response.status)
        print("FINAL URL:", response.geturl())

        content_type = response.headers.get(
            "Content-Type", ""
        )
        print("CONTENT TYPE:", content_type)

        html = response.read().decode(
            response.headers.get_content_charset() or "utf-8",
            errors="replace"
        )

    return html


def main():
    print("=" * 60)
    print("VERIDEX - HAICOP PAGE DIAGNOSTICS")
    print("UTC:", datetime.now(timezone.utc).isoformat())
    print("=" * 60)

    html = fetch_html(URL)

    print("\nHTML LENGTH:", len(html))
    print("TENDER-105409 FOUND:", "Tender-105409" in html)
    print("TENDER-105408 FOUND:", "Tender-105408" in html)

    parser = PageInspector()
    parser.feed(html)

    print("\n--- FORMS ---")
    print(json.dumps(
        parser.forms,
        ensure_ascii=False,
        indent=2
    )[:16000])

    print("\n--- INPUTS ---")
    print(json.dumps(
        parser.inputs,
        ensure_ascii=False,
        indent=2
    )[:10000])

    print("\n--- SELECTS ---")
    print(json.dumps(
        parser.selects,
        ensure_ascii=False,
        indent=2
    )[:12000])

    print("\n--- PAGINATION / TENDER LINKS ---")
    matches = []

    for link in parser.links:
        attrs = link["attributes"]
        href = str(attrs.get("href", ""))
        text = link["text"].strip()

        if (
            re.search(r"Tender-\d+", href, re.I)
            or re.search(r"page|paginate|draw|start", href, re.I)
            or text in ["1", "2", "3", "4", "5", "الأخير", "الأول"]
        ):
            matches.append({
                "text": text,
                "href": href,
                "attributes": attrs
            })

    print(json.dumps(
        matches[:100],
        ensure_ascii=False,
        indent=2
    )[:16000])

    print("\n--- JAVASCRIPT FILES ---")
    print(json.dumps(
        parser.scripts,
        ensure_ascii=False,
        indent=2
    )[:12000])

    print("\n--- PAGE SOURCE CLUES ---")

    patterns = [
        r"Tender-\d+",
        r"paginate",
        r"pagination",
        r"draw",
        r"recordsTotal",
        r"recordsFiltered",
        r"ajax",
        r"csrf",
        r"__RequestVerificationToken"
    ]

    for pattern in patterns:
        found = re.findall(
            pattern,
            html,
            flags=re.IGNORECASE
        )
        print(pattern, "=>", len(found), "matches")

    print("\n--- HTML SNIPPETS ---")

    for tender_id in ["Tender-105409", "Tender-105408"]:
        position = html.find(tender_id)

        if position >= 0:
            print("\n", tender_id)
            print(html[
                max(0, position - 500):
                position + 1200
            ])

    print("\nDIAGNOSTIC COMPLETED")
    print("No opportunity records were modified.")


if __name__ == "__main__":
    main()
