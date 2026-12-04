#!/usr/bin/env python3
"""Split a paragraph where the e-book glued the lines of two people together, and move the casting of the chapter along.
split.py WORK_DIR CHAPTER INDEX "first words of the next line" SPEAKER    ("— Вы первый? — Да." -> "Да." Худой)
With several cuts in one chapter start from the end, so that the earlier indexes stay valid."""
import json, re, sys

work, cid, index, start, who = sys.argv[1].rstrip("/"), sys.argv[2], int(sys.argv[3]), sys.argv[4], sys.argv[5]
path, cast_path = f"{work}/chapters/{cid}.txt", f"{work}/cast/{cid}.json"
pars = [re.sub(r"^\[\d+\][* ] ", "", l) for l in open(path, encoding="utf-8").read().splitlines()]
m = re.search(r"\s*—\s*" + re.escape(start), pars[index])
if not m: sys.exit(f"[{index}] has no line that starts with {start!r}: {pars[index]}")
pars[index:index + 1] = [pars[index][:m.start()].strip(), "— " + pars[index][m.start():].strip().lstrip("— ")]
cast = json.load(open(cast_path, encoding="utf-8")); move = lambda i: str(int(i) + (int(i) > index))
for key in ("speakers", "fused"): cast[key] = {move(i): v for i, v in cast.get(key, {}).items()}
cast["loud"] = [move(i) for i in cast.get("loud", [])]; cast["speakers"][str(index + 1)] = who
open(path, "w", encoding="utf-8").write("".join(f"[{i}]{'*' if p.startswith('—') else ' '} {p}\n" for i, p in enumerate(pars)))
json.dump(cast, open(cast_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"{cid} [{index}] {pars[index]}\n{cid} [{index + 1}] {who}: {pars[index + 1]}")
