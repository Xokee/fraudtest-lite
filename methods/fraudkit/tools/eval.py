#!/usr/bin/env python3
"""python tools/eval.py testset [results.csv]"""
import csv, json, sys, collections
from pathlib import Path
t = Path(sys.argv[1]); res = t/(sys.argv[2] if len(sys.argv) > 2 else "results.csv")
pred = {r["id"].zfill(5): r["decision"].strip().lower() for r in csv.DictReader(open(res,encoding="utf-8-sig"))}
rows = [m for m in map(json.loads, open(t/"key.jsonl",encoding="utf-8")) if m["id"] in pred]
for m in rows: m["d"] = pred[m["id"]]
err = sum(m["d"] == "error" for m in rows); rows = [m for m in rows if m["d"] != "error"]
def table(title, keys):
    s = collections.defaultdict(lambda: [0,0])
    for m in rows:
        k = tuple(m[i] for i in keys); s[k][0] += m["d"] in m["expected"]; s[k][1] += 1
    print(f"\n== {title} =="); [print(*k, f"{a}/{b} = {a/b:.0%}") for k,(a,b) in sorted(s.items())]
print(f"有效 {len(rows)}，错误 {err}。good=正确放行率，bad=检出率")
table("按可检测性", ["truth","level"]); table("按来源/格式/类型", ["source","format","truth","kind"])
pairs = collections.defaultdict(lambda: {"good":[], "bad":[]})
for m in rows: pairs[m["pair"]][m["truth"]].append(m)
s = collections.Counter()
for p in pairs.values():
    for g in p["good"]:
        for b in p["bad"]:
            if b["level"] == "reference": continue
            gf, bf = g["d"] in ("review","reject"), b["d"] in ("review","reject")
            s["正确区分" if bf and not gf else "两者都报警" if bf else "两者都放过" if not gf else "判反"] += 1
print("\n== 真伪成对对比(不含单件无法判断的类型) ==", dict(s))
