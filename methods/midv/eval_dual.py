#!/usr/bin/env python3
"""Evaluate dual quality/tamper results separately: python eval_dual.py ts_dev [results_dual.csv]"""
import csv, json, sys, collections
from pathlib import Path
t = Path(sys.argv[1]); res = t / (sys.argv[2] if len(sys.argv) > 2 else "results_dual.csv")
pred = {str(r["id"]).zfill(5): r for r in csv.DictReader(open(res, encoding="utf-8-sig"))}
rows = [m for m in map(json.loads, open(t / "key.jsonl", encoding="utf-8")) if str(m["id"]).zfill(5) in pred]
# join label/view/variant from the package manifests (key.jsonl intentionally has no labels at inference time)
labels = {}
for cand in (t.parents[1]/"manifests"/("midv_dev.jsonl" if "dev" in t.name else "midv_test.jsonl"),):
    if cand.exists():
        for r in map(json.loads, open(cand, encoding="utf-8")): labels[str(r.get("id")).zfill(5)] = r
for m in rows:
    if str(m["id"]).zfill(5) in labels and "label" not in m:
        for k in ("label", "view", "variant", "category", "condition"):
            if k in labels[str(m["id"]).zfill(5)]: m[k] = labels[str(m["id"]).zfill(5)][k]
for m in rows:
    r = pred[str(m["id"]).zfill(5)]
    m["quality"] = r.get("quality", "error"); m["tamper"] = r.get("tamper", "error")
rows = [m for m in rows if m["quality"] != "error" and m["tamper"] != "error"]
print(f"valid {len(rows)}; rows in key total {sum(1 for _ in open(t/'key.jsonl', encoding='utf-8'))}")
def group(title, key):
    s = collections.defaultdict(lambda: [0, 0])
    for m in rows:
        k = m.get(key); s[k][0] += 1; s[k][1] += 1
    print(f"\n== {title} ==")
    for k, v in sorted(s.items(), key=lambda kv: str(kv[0])): print(" ", k, v[0])
print("\n== quality by label ==")
q = collections.defaultdict(lambda: collections.Counter())
for m in rows: q[m.get("label", "-")][m["quality"]] += 1
for k, v in sorted(q.items()): print(" ", k, dict(v))
print("\n== tamper by label ==")
tm = collections.defaultdict(lambda: collections.Counter())
for m in rows: tm[m.get("label", "-")][m["tamper"]] += 1
for k, v in sorted(tm.items()): print(" ", k, dict(v))
good = [m for m in rows if m.get("truth") == "good"]
bad = [m for m in rows if m.get("truth") == "bad"]
print("\n== split by view ==")
for view in sorted({m.get("view") for m in rows}):
    g = [m for m in good if m.get("view") == view]; b = [m for m in bad if m.get("view") == view]
    print(f" {view}: good n={len(g)} quality_pass={sum(m['quality']=='pass' for m in g)} tamper_alert={sum(m['tamper']!='clear' for m in g)} | bad n={len(b)} tamper_alert={sum(m['tamper']!='clear' for m in b)}")
print("\n== key summary ==")
print(" quality:", dict(collections.Counter(m["quality"] for m in rows)))
print(" tamper:", dict(collections.Counter(m["tamper"] for m in rows)))
print(" good quality_pass:", sum(m["quality"] == "pass" for m in good), "/", len(good))
print(" good tamper_alert:", sum(m["tamper"] != "clear" for m in good), "/", len(good))
print(" bad tamper_alert:", sum(m["tamper"] != "clear" for m in bad), "/", len(bad))
