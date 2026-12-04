#!/usr/bin/env python3
"""Check the casting and build the phrase lists for the engine. build.py WORK_DIR [CHAPTER_ID...]

Reads book.json, chapters/, cast/NNN.json ({"speakers": {"12": "Анна"}, "fused": {"12": "first words"}, "loud": ["12"]}),
characters.json ({"Анна": "woman"}) and spoken.json ({"«ВОГ-25»": "«вог двадцать пять»"}). Writes phrases/NNN.json.
Refuses to build while a speech line has no speaker, a speaker has no voice or digits and Latin letters are left."""
import json, os, random, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from booktext import pieces, roles, sentences, tidy
from settings import DIR

PAUSE = {"n>n": (.35, .6), "par": (.45, .75), "s>n": (.15, .35), "n>s": (.15, .4), "s>s": (.25, .5)}  # seconds, measured on the narrator
JOIN, LONG = 170, 230  # characters: sentences are joined up to JOIN, longer than LONG are split


def load(path, default=None):
    if default is not None and not os.path.exists(path): return default
    return json.load(open(path, encoding="utf-8"))


def chapter_phrases(pars, say, cast, voice_of, voices, seed):
    rnd, out, inside, scene = random.Random(seed), [], set(), []

    def add(voice, role, text, par):
        text = text.strip().strip("—").strip()
        if not re.search(r"[^\W_]", text): return
        if out:
            q = out[-1]; kind = "par" if q["par"] != par else f"{q['role']}>{role}"; q["gap"] = round(rnd.uniform(*PAUSE[kind]), 2)
        out.append(dict(voice=voice, role=role, text=text, par=par, gap=0.6))

    def speak(voice, role, text, par):
        buf = ""
        for a, b in sentences(text, 0, len(text)):
            s = text[a:b].strip()
            if buf and len(buf) + len(s) > JOIN: add(voice, role, buf, par); buf = ""
            if len(s) > LONG:
                *first, s = pieces(s)
                for p in first: add(voice, role, p, par); inside.add(len(out) - 1)
            buf = f"{buf} {s}".strip()
        add(voice, role, buf, par)

    if say: add("author", "n", say, -1)
    for i, p in enumerate(pars):
        if not re.search(r"[^\W_]", p):  # "* * *"; a line of digits is text and has to be spelled out
            if out: scene.append(len(out) - 1)
            continue
        for role, a, b in roles(p):
            seg, tail, glued = p[a:b], "", cast.get("fused", {}).get(str(i))
            if role == "s" and glued and glued in seg: k = seg.index(glued); seg, tail = seg[:k], seg[k:]
            voice = "author"
            if role == "s":
                voice = voice_of[cast["speakers"][str(i)]]
                if str(i) in map(str, cast.get("loud", [])) and f"{voice}_loud" in voices: voice += "_loud"
            speak(voice, role, seg, i)
            if tail.strip(): speak("author", "n", tail, i)
    for k in inside: out[k]["gap"] = 0.12
    for k in scene: out[k]["gap"] = 1.6
    if say: out[0]["gap"] = 1.2
    out[-1]["gap"] = 2.0
    return out


def main(work, only):
    book = load(f"{work}/book.json"); say = load(f"{work}/spoken.json", {}); voice_of = load(f"{work}/characters.json", {})
    vf = f"{DIR}/voices/{book['voice']}.json"; errors, result, used = [], {}, {}
    if not os.path.exists(vf): sys.exit(f"no descriptions of the voice {book['voice']!r}: set VOICE_NAME or \"voice\" in book.json and run voice.sh deploy")
    voices = load(vf)
    def spoken(t):  # whole words only: "ОК" must not touch "ПОТОК"
        for a in sorted(say, key=len, reverse=True):
            t = re.sub((r"(?<!\w)" if a[0].isalnum() else "") + re.escape(a) + (r"(?!\w)" if a[-1].isalnum() else ""), lambda m: say[a], t)
        return t
    for who, v in voice_of.items():
        if v not in voices: errors.append(f"characters.json: {who} has unknown voice {v!r}, known: {sorted(voices)}")
    for n, c in enumerate(book["chapters"], 1):
        if only and c["id"] not in only: continue
        pars = [re.sub(r"^\[\d+\][* ] ", "", l) for l in open(f"{work}/chapters/{c['id']}.txt", encoding="utf-8").read().splitlines()]
        cast = load(f"{work}/cast/{c['id']}.json", {"speakers": {}}); before = len(errors)
        for i in cast["speakers"]:  # speech that lost its dash, usually under a drop cap
            if not pars[int(i)].startswith("—"): pars[int(i)] = "— " + pars[int(i)]
        for i, p in enumerate(pars):
            if p.startswith("—"):
                who = cast["speakers"].get(str(i))
                if not who: errors.append(f"{c['id']} [{i}] no speaker: {p[:70]}")
                elif who not in voice_of: errors.append(f"{c['id']} [{i}] speaker {who!r} is not in characters.json")
        for i, g in cast.get("fused", {}).items():
            if g not in pars[int(i)]: errors.append(f"{c['id']} [{i}] fused text not found: {g!r}")
        if len(errors) > before: continue
        r = chapter_phrases([tidy(spoken(p)) for p in pars], spoken(c["say"]), cast, voice_of, voices, n)
        for x in r:
            m = re.search(r"[^\s]*[0-9A-Za-z№%&][^\s]*", x["text"])
            if m: errors.append(f"{c['id']} [{x['par']}] cannot be read: {m.group()!r} in {x['text'][:80]!r}, add it to spoken.json")
            used[x["voice"]] = used.get(x["voice"], 0) + 1
        result[c["id"]] = r
    if errors:
        print("\n".join(errors[:60])); sys.exit(f"{len(errors)} problems, nothing was written")
    os.makedirs(f"{work}/phrases", exist_ok=True)
    for cid, r in result.items(): json.dump(r, open(f"{work}/phrases/{cid}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print(f"{len(result)} chapters, {sum(map(len, result.values()))} phrases, voices {used}")


if __name__ == "__main__":
    main(sys.argv[1].rstrip("/"), set(sys.argv[2:]))
