#!/usr/bin/env python3
"""Turn an epub into a working folder for voicing. extract.py BOOK.epub WORK_DIR

Writes book.json (metadata and the chapter list), cover.*, chapters/NNN.txt with numbered paragraphs ("*" marks
paragraphs that start with a dialogue dash) and to_say.txt with every place the model cannot read as written."""
import html, json, os, posixpath, re, sys, zipfile
from html.parser import HTMLParser
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from booktext import tidy
from settings import setting

MAX_CHAPTER = 45000  # characters; longer chapters are split so that one failure costs minutes, not hours
BLOCKS = {"p", "li", "blockquote", "h1", "h2", "h3", "h4", "h5", "h6", "dd", "dt"}
ORDINALS = ("первая вторая третья четвёртая пятая шестая седьмая восьмая девятая десятая одиннадцатая двенадцатая тринадцатая "
            "четырнадцатая пятнадцатая шестнадцатая семнадцатая восемнадцатая девятнадцатая").split()
TENS = {20: ("двадцатая", "двадцать"), 30: ("тридцатая", "тридцать"), 40: ("сороковая", "сорок"), 50: ("пятидесятая", "пятьдесят"),
        60: ("шестидесятая", "шестьдесят"), 70: ("семидесятая", "семьдесят"), 80: ("восьмидесятая", "восемьдесят"), 90: ("девяностая", "девяносто")}


def ordinal(n):
    if 1 <= n <= 19: return ORDINALS[n - 1]
    if 20 <= n <= 99: return TENS[n // 10 * 10][0] if n % 10 == 0 else f"{TENS[n // 10 * 10][1]} {ORDINALS[n % 10 - 1]}"
    return str(n)


def roman(s):
    values = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}; total = 0
    for a, b in zip(s, s[1:] + " "): total += values[a] if values.get(b, 0) <= values[a] else -values[a]
    return total


def natural(name):
    """"Толстой Лев Николаевич" -> "Лев Толстой": many e-books put the surname first. Check the result, "Лев Толстой" is turned round too."""
    w = name.split()
    return f"{w[1]} {w[0]}" if len(w) in (2, 3) else name


def spoken_title(title):
    """"Глава 3 / ЗВЕРИНЕЦ" -> "Глава третья. Зверинец." """
    parts = []
    for p in title.split("\n"):
        p = p.strip(" .[]")
        p = re.sub(r"^(Глава|Часть|Книга)\s+(\d+)\b", lambda m: f"{m[1]} {ordinal(int(m[2]))}", p, flags=re.I)
        p = re.sub(r"^(Глава|Часть|Книга)\s+([IVXLC]+)\b", lambda m: f"{m[1]} {ordinal(roman(m[2]))}", p, flags=re.I)
        if re.fullmatch(r"\d+", p): p = f"Глава {ordinal(int(p))}"
        if p.isupper() and len(p) > 3: p = p.capitalize()
        if p: parts.append(p)
    return ". ".join(parts) + "." if parts else ""


class Blocks(HTMLParser):
    """Collect (level, text): level 1-6 for headings, 0 for paragraphs."""

    def __init__(self):
        super().__init__(convert_charrefs=True); self.out, self.buf, self.tag, self.skip = [], [], None, []

    def flush(self):
        text = "\n".join(re.sub(r"\s+", " ", x).strip() for x in "".join(self.buf).split("\0")).strip(); self.buf = []
        if text:
            level = int(self.tag[1]) if self.tag and re.fullmatch("h[1-6]", self.tag) else 0
            self.out.append((level, text if level else text.replace("\n", " ")))

    def handle_starttag(self, tag, attrs):
        a = dict(attrs); kind = f"{a.get('epub:type', '')} {a.get('class', '')} {a.get('role', '')}"
        if self.skip or tag in ("head", "script", "style", "svg") or (tag == "a" and re.search(r"noteref|footnote", kind)):
            if tag not in ("br", "img", "meta", "link", "hr", "image"): self.skip.append(tag)
            return
        if tag in BLOCKS or tag == "div": self.flush(); self.tag = tag
        if tag == "br": self.buf.append("\0")
        if tag == "hr": self.flush(); self.out.append((0, "* * *"))

    def handle_startendtag(self, tag, attrs):
        if not self.skip and tag == "br": self.buf.append("\0")

    def handle_endtag(self, tag):
        if self.skip:
            if tag == self.skip[-1]: self.skip.pop()
            return
        if tag in BLOCKS or tag == "div": self.flush(); self.tag = None

    def handle_data(self, data):
        if not self.skip: self.buf.append(data)


def read_epub(path):
    z = zipfile.ZipFile(path); local = lambda e: e.tag.rsplit("}", 1)[-1]
    opf = next(e.get("full-path") for e in ET.fromstring(z.read("META-INF/container.xml")).iter() if local(e) == "rootfile")
    root, base = ET.fromstring(z.read(opf)), posixpath.dirname(opf); meta, items, spine = {}, {}, []
    for e in root.iter():
        n = local(e)
        if n in ("title", "creator", "date", "description") and e.text: meta.setdefault(n, e.text.strip())
        if n == "item": items[e.get("id")] = e
        if n == "itemref" and e.get("linear") != "no": spine.append(e.get("idref"))
        if n == "meta" and e.get("property") == "belongs-to-collection" and e.text: meta["series"] = e.text.strip()
    cover_id = next((e.get("content") for e in root.iter() if local(e) == "meta" and e.get("name") == "cover"), None)
    cover = next((i for k, i in items.items() if "cover-image" in (i.get("properties") or "") or k == cover_id), None)
    full = lambda i: posixpath.normpath(posixpath.join(base, i.get("href"))); blocks = []
    for ref in spine:
        if "nav" in (items[ref].get("properties") or "") or re.search(r"footnote|notes\.x", items[ref].get("href")): continue
        p = Blocks(); p.feed(z.read(full(items[ref])).decode("utf-8")); p.flush(); blocks += p.out
    return meta, (z.read(full(cover)), posixpath.splitext(full(cover))[1]) if cover is not None else None, blocks


def chapters_of(blocks):
    """Start a chapter at every heading. Headings without text of their own (book title, parts) go to the next chapter."""
    chapters, pending, cur = [], [], None
    for level, text in blocks:
        if level:
            if cur and not cur["pars"]: pending += cur["heads"]; chapters.pop()
            cur = dict(heads=pending + [(level, text)], pars=[]); pending = []; chapters.append(cur)
        else:
            if cur is None: cur = dict(heads=[], pars=[]); chapters.append(cur)
            cur["pars"].append(tidy(text))
    out = []
    for c in (c for c in chapters if any(re.search(r"\w", p) for p in c["pars"])):
        size, piece = 0, []; pieces = [piece]
        for p in c["pars"]:
            at_break = not re.search(r"[A-Za-zА-Яа-яЁё]", p)
            if size > MAX_CHAPTER * (0.6 if at_break else 1): piece = []; pieces.append(piece); size = 0
            piece.append(p); size += len(p)
        for n, piece in enumerate(pieces):
            out.append(dict(heads=c["heads"] if n == 0 else [], pars=piece, part=(n + 1, len(pieces))))
    return out


def main(epub, work):
    meta, cover, blocks = read_epub(epub); os.makedirs(f"{work}/chapters", exist_ok=True)
    title = re.sub(r"^\([^)]*\)\s*", "", meta.get("title", "")); chapters, outer, to_say = [], {}, []
    parts = chapters_of(blocks); seen = {w.lower() for c in parts for p in c["pars"] for w in re.findall(r"[А-Яа-яЁё]+", p)}
    for n, c in enumerate(parts, 1):
        cid = f"{n:03d}"
        for level, text in c["heads"]:
            outer = {k: v for k, v in outer.items() if k < level}; outer[level] = text
        names = [h.split("\n")[0].strip(" .[]") for _, h in sorted(outer.items()) if title.lower() not in h.replace("\n", " ").lower()]
        show = ". ".join(names) or title or f"Глава {n}"
        if c["part"][1] > 1: show += f" ({c['part'][0]}/{c['part'][1]})"
        say = " ".join(filter(None, (spoken_title(h) for _, h in c["heads"])))
        chapters.append(dict(id=cid, title=show, say=say, chars=sum(map(len, c["pars"])), speech=sum(p.startswith("—") for p in c["pars"])))
        open(f"{work}/chapters/{cid}.txt", "w", encoding="utf-8").write("".join(f"[{i}]{'*' if p.startswith('—') else ' '} {p}\n" for i, p in enumerate(c["pars"])))
        for i, p in enumerate(c["pars"]):
            for m in re.finditer(r"[^\s«»(]*(?:\d|[A-Za-zіїєІЇЄ]|№|&|%|°|[\\/])[^\s«»)]*|\b[А-ЯЁ]{2,}\b|[а-яё]['’][а-яё]", p):
                to_say.append(f"{cid} [{i}] {m.group()} :: …{p[max(0, m.start() - 35):m.end() + 35]}…")
            for m in re.finditer(r"\b([А-Яа-яЁё]{2,})-([а-яё]{2,})\b", p):  # "Ка-тя": a line break of the printed page left inside a word
                if (m[1] + m[2]).lower() in seen: to_say.append(f"{cid} [{i}] BROKEN WORD? {m.group()} :: …{p[max(0, m.start() - 35):m.end() + 35]}…")
    book = dict(title=title, author=natural(meta.get("creator", "")), year=meta.get("date", "")[:4], series=meta.get("series", ""), cover="", voice=setting("VOICE_NAME", ""), chapters=chapters)
    if cover: book["cover"] = "cover" + cover[1].lower(); open(f"{work}/{book['cover']}", "wb").write(cover[0])
    json.dump(book, open(f"{work}/book.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    open(f"{work}/to_say.txt", "w", encoding="utf-8").write("\n".join(to_say) + "\n")
    chars = sum(c["chars"] for c in chapters)
    print(f"{title} / {book['author']}: {len(chapters)} chapters, {chars} characters (about {chars / 47500:.1f} h of audio), {sum(c['speech'] for c in chapters)} speech paragraphs, {len(to_say)} places in to_say.txt")


if __name__ == "__main__":
    main(*sys.argv[1:3])
