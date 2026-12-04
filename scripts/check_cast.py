#!/usr/bin/env python3
"""Check the casting of chapters. check_cast.py WORK_DIR [CHAPTER_ID...] ; exit code 1 when something is missing.

Missing: a speech paragraph without a speaker, an unknown index, a "fused" string that is not in its paragraph.
Doubtful: the author's remark names somebody else ("— …, — сказал Иван" cast as Пётр), or a first-person narrator has two names."""
import collections, glob, json, os, re, sys

VERB = ("сказал спросил ответил произнес произнёс пробормотал буркнул хмыкнул возразил кивнул проворчал пояснил добавил повторил протянул объяснил крикнул заорал прошептал воскликнул "
        "согласился усмехнулся отозвался удивился поинтересовался рявкнул вздохнул продолжил предложил заметил бросил отрезал признался сообщил уточнил позвал проговорил выдохнул").split()
REMARK = re.compile(r"[,.!?…]\s—\s(?:[а-яё]+\s)?(?:" + "|".join(VERB) + r")а?\s(?:[а-яё]+о\s|мне\s|ему\s|ей\s)?([А-ЯЁ][а-яё]+|я)\b")


def paragraphs(path):
    out = {}
    for line in open(path, encoding="utf-8"):
        m = re.match(r"\[(\d+)\]([* ])\s*(.*)", line.rstrip("\n"))
        if m: out[m[1]] = (m[2] == "*", m[3])
    return out


def load_voices(work):
    """Two names of one person have one voice in characters.json, when it is already written."""
    return json.load(open(f"{work}/characters.json", encoding="utf-8")) if os.path.exists(f"{work}/characters.json") else {}


def check(work, ids):
    missing, doubtful = [], []; load = lambda i: json.load(open(f"{work}/cast/{i}.json", encoding="utf-8"))
    voice = load_voices(work)
    names = {v for f in glob.glob(f"{work}/cast/*.json") for v in json.load(open(f, encoding="utf-8"))["speakers"].values()}
    for i in ids:
        if not os.path.exists(f"{work}/cast/{i}.json"): missing.append(f"{i} no cast/{i}.json"); continue
        par, c, me = paragraphs(f"{work}/chapters/{i}.txt"), load(i), collections.Counter()
        missing += [f"{i} [{k}] no speaker: {t[:70]}" for k, (speech, t) in par.items() if speech and k not in c["speakers"]]
        missing += [f"{i} [{k}] no such paragraph" for k in [*c["speakers"], *map(str, c.get("loud", [])), *c.get("fused", {})] if k not in par]
        missing += [f"{i} [{k}] fused text not found: {v!r}" for k, v in c.get("fused", {}).items() if k in par and v not in par[k][1]]
        for k, who in c["speakers"].items():
            m = REMARK.search(par.get(k, (0, ""))[1])
            if m and m[1] == "я": me[who] += 1
            elif m and m[1] in names and voice.get(m[1], m[1]) != voice.get(who, who): doubtful.append(f"{i} [{k}] cast as {who}, the remark says {m[1]}: {par[k][1][:110]}")
        if len(me) > 1: doubtful.append(f"{i} the narrator \"я\" has several names: {dict(me)}")
    return missing, doubtful


if __name__ == "__main__":
    work = sys.argv[1].rstrip("/"); ids = sys.argv[2:] or [c["id"] for c in json.load(open(f"{work}/book.json", encoding="utf-8"))["chapters"]]
    missing, doubtful = check(work, ids)
    print("\n".join([*(f"MISSING {x}" for x in missing), *(f"doubtful {x}" for x in doubtful)] or [f"{len(ids)} chapters OK"])); sys.exit(bool(missing))
