#!/usr/bin/env python3
"""Find and download books from a home library server. library.py search "QUERY" | library.py get ID DEST.epub
Optional: needs BOOK_LIBRARY in the settings, a server with /?q=QUERY and /download/ID.epub."""
import html, os, re, sys, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from settings import setting

BASE = setting("BOOK_LIBRARY") or sys.exit("BOOK_LIBRARY is not set, ask the user for the epub file")


def fetch(path):
    with urllib.request.urlopen(BASE + path, timeout=60) as r:
        return r.read()


def search(query):
    page = fetch("/?" + urllib.parse.urlencode({"q": query})).decode("utf-8")
    page = page[page.index("<main>"):page.index("</main>")]
    parts = re.split(r'href="/download/(\d+)\.epub"', page)
    if len(parts) == 1:
        print("nothing found")
    for before, book_id in zip(parts[::2], parts[1::2]):
        text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]*>?", " ", before))).strip()
        print(book_id, "|", re.sub(r"^.*?FB2 ", "", text)[-200:])


if __name__ == "__main__":
    if sys.argv[1] == "search":
        search(sys.argv[2])
    else:
        data = fetch(f"/download/{int(sys.argv[2])}.epub")
        if data[:2] != b"PK":
            sys.exit("the library did not return an epub")
        open(sys.argv[3], "wb").write(data)
        print(sys.argv[3], len(data) // 1024, "KB")
