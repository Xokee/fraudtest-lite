#!/usr/bin/env python3
"""基线规则(仅 PDF): 存在增量更新则 review。  python tools/rules.py testset  -> results_rules.csv"""
import csv, json, sys
from pathlib import Path
t = Path(sys.argv[1]); n = 0
with open(t/"results_rules.csv","w",newline="",encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["id","decision","reason"])
    for line in open(t/"key.jsonl", encoding="utf-8"):
        m = json.loads(line)
        if m["format"] != "pdf": continue
        inc = (t/"blind"/m["files"][0]).read_bytes().count(b"%%EOF") > 1
        w.writerow([m["id"], "review" if inc else "pass", "incremental_update" if inc else ""]); n += 1
print("PDF 案例", n)
