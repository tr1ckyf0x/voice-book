"""Book text helpers shared by dataset cutting and synthesis: normalisation, role split, sentences, stress marks."""
import re

WORD = re.compile(r"[а-яёa-z0-9]+", re.I)
DASH = r"[—–-]"
# Letters of Russian only: Ukrainian or surzhyk lines are dropped by the ASR match, not here.
KEEP = re.compile(r"[^ !\"'()+,\-.:;?«»А-Яа-яЁё–—…]")


def norm(word):
    return word.lower().replace("ё", "е")


LATIN, CYRILLIC = "aceopxyABCEHKMOPTX", "асеорхуАВСЕНКМОРТХ"  # letters that look the same


def one_alphabet(word):
    """"фигуpa" with a Latin "pa" -> "фигура", "Мark" with a Cyrillic "М" -> "Mark": scanned books mix the look-alikes."""
    latin, cyrillic = re.findall("[A-Za-z]", word), re.findall("[А-Яа-яЁё]", word)
    if not latin or not cyrillic: return word
    if all(x in LATIN for x in latin): return word.translate(str.maketrans(LATIN, CYRILLIC))
    if all(x in CYRILLIC for x in cyrillic): return word.translate(str.maketrans(CYRILLIC, LATIN))
    return word


def tidy(text):
    text = re.sub("[\u00ad\u200b-\u200d\u2060\ufeff]", "", text)  # soft hyphens and other invisible characters from scanned books
    text = re.sub(r"\s*\[\d+\]\s*\[broken external link:[^\n]*?note_\d+\]|\[\d{1,3}\]", "", text)  # footnote marks
    text = re.sub(r"(?<=[А-Яа-яЁё])['’](?=[А-Яа-яЁё])", "", text)  # "м'еня": an accent shown with apostrophes
    text = text.replace("...", "…").replace("́", "").replace("“", "«").replace("”", "»").replace("„", "«")
    text = re.sub(rf"(^|(?<=\s)){DASH}(?=\s)", "—", text)
    text = re.sub(r"[A-Za-zА-Яа-яЁё]+", lambda m: one_alphabet(m[0]), text)
    return re.sub(r"\s+", " ", text).strip()


# A word that reads like the verb of an author remark: "хмыкнул", "спросила", "отозвались", "кивает"
REMARK_VERB = re.compile(r"\b(?:(?:за|у|при|на|по|про|вы|от|под|с|о|об|до|пере|из|раз|в)?(?:мер|лег|лёг|вис|лез|мог|нес|нёс|вез|вёз|полз|молк|тих|стиг|греб|грёб|пек|тек|рос)|исчез|сник|поник|окреп|ослеп|оглох|"
                         r"[а-яё]{2,}(?:гся|кся|рся|зся))\b|\b[а-яё]{2,}(?:л|ла|ло|ли|лся|лась|лось|лись|ет|ит|ют|ут|ят|ат|ется|ится|ются|ятся)\b")


def is_remark(text, after):
    """Does the piece after a dash belong to the author? `after` is the sign before the dash."""
    if text[:1].islower(): return True
    if after == ",":  # "Город, — Москва": a capital after a comma is still speech,
        # unless a remark with a verb sits between two dashes: "— Но там, — Аркадий махнул рукой, — кто-то есть."
        # The speech goes on after it in the same sentence, so the remark ends with a comma and holds no full stop.
        return text.rstrip().endswith(",") and not re.search(r"[.!?…]\s", text) and bool(REMARK_VERB.search(" ".join(text.lower().split()[:5])))
    if after not in ".!?…": return False
    return bool(REMARK_VERB.search(text.lower()[:120]))  # "— Безоружный? — Усатый хмыкнул." but not "— Вы первый? — Да."


def roles(par):
    """Split a tidied paragraph into (role, start, end) spans: 'n' author, 's' character speech.

    Russian dialogue: "— Speech, — author words. — Speech." Roles flip at a dash that follows , . ! ? … or :.
    """
    if not par.startswith("—"):
        return [("n", 0, len(par))]
    spans, role, start = [], "s", 1; marks = list(re.finditer(r"(?<=[,.!?…:])\s—\s", par))
    for k, m in enumerate(marks):
        piece = par[m.end():marks[k + 1].start() if k + 1 < len(marks) else len(par)]
        if role == "s" and not is_remark(piece, par[m.start() - 1]):
            continue  # a dash inside speech, not an author remark
        spans.append((role, start, m.start())); start = m.end()
        role = "n" if role == "s" else "s"
    spans.append((role, start, len(par)))
    return [s for s in spans if WORD.search(par[s[1]:s[2]])]


def sentences(par, start, end):
    """Yield (start, end) offsets of sentences inside par[start:end]."""
    pos = start
    for m in re.finditer(r"[.!?…]+[»\")]*(?=\s+[«\"(]?[А-ЯЁA-Z—0-9])", par[start:end]):
        stop = start + m.end()
        if WORD.search(par[pos:stop]):
            yield pos, stop
            pos = stop
    if WORD.search(par[pos:end]):
        yield pos, end


def pieces(text, limit=170):
    """Split a long sentence at punctuation: the model garbles the end of phrases much longer than its training clips."""
    parts, buf = [], ""
    for p in re.findall(r".+?(?:[.!?…]+\s+|[;:]\s+|,\s+|\s—\s+|$)", text):
        if buf and len(buf) + len(p) > limit: parts.append(buf.strip()); buf = ""
        buf += p
    return parts + [buf.strip()] if buf.strip() else parts


# Words that RUAccent often turns into a rare twin with ё by context: небо -> нёбо, далеко -> далёко, самое -> самоё
NEVER_YO = "небо неба небе небу небом далеко недалеко самое шлем берег лет осел слез стежки сел села".split()


class Stress:
    """RUAccent wrapper. Title-case words are lowercased first: RUAccent reads them better that way."""

    def __init__(self, device="CPU"):
        from ruaccent import RUAccent
        self.ru = RUAccent()
        self.ru.load(omograph_model_size="turbo3.1", use_dictionary=True, tiny_mode=False, device=device)
        for w in NEVER_YO: self.ru.yo_homographs.pop(w, None)

    def __call__(self, text):
        low = re.sub(r"\b([А-ЯЁ])([а-яё+]*)", lambda m: m.group(1).lower() + m.group(2), text)
        marked, out, i = self.ru.process_all(low), [], 0
        text = text.replace("+", "")  # stress marks set by hand are kept by RUAccent
        if len(marked.replace("+", "")) != len(text):
            return marked
        for ch in marked:
            if ch == "+":
                out.append(ch); continue
            out.append(ch.upper() if text[i].isupper() else ch); i += 1
        return "".join(out)
