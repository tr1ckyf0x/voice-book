"""List the words whose stress RUAccent guesses (not in its dictionary) and the places where it turned е into ё by context.
stress.py PHRASES_DIR ; output: count, word as it will be spoken, an example. Runs on the CPU."""
import collections, glob, json, os, re, sys
from multiprocessing import Pool
from booktext import Stress

S = None


def init():
    global S
    S = Stress()


def look(text):
    found = []; marked = S(text); plain = marked.replace("+", "")
    if len(plain) != len(text.replace("+", "")): return found
    by_hand = {m.group().replace("+", "").lower() for m in re.finditer(r"[А-Яа-яЁё+]*\+[А-Яа-яЁё+]*", text)}
    words, source = re.findall(r"[А-Яа-яЁё+]+", marked), re.findall(r"[А-Яа-яЁё+]+", text)
    for w, src in zip(words, source):
        bare, orig = w.replace("+", "").lower(), src.replace("+", "").lower()
        if orig in by_hand or sum(c in "аеёиоуыэюя" for c in bare) < 2 and bare == orig: continue
        if bare != orig and orig in S.ru.yo_homographs: found.append(("ё", w.lower(), text[:110]))
        elif bare not in S.ru.accents and bare not in S.ru.omographs and "ё" not in bare: found.append(("?", w.lower(), text[:110]))
    return found


if __name__ == "__main__":
    texts = [x["text"] for f in sorted(glob.glob(f"{sys.argv[1]}/*.json")) for x in json.load(open(f, encoding="utf-8"))]
    os.environ["OMP_NUM_THREADS"] = "2"; count, example = collections.Counter(), {}
    with Pool(6, init) as p:
        for r in p.imap_unordered(look, texts, chunksize=32):
            for kind, w, t in r: count[kind, w] += 1; example.setdefault((kind, w), t)
    for (kind, w), n in sorted(count.items(), key=lambda t: (t[0][0] != "ё", -t[1], t[0][1])): print(n, kind, w, "|", example[kind, w] if kind == "ё" or n < 3 else "")
