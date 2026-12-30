#!/usr/bin/env python3
"""从 prepared/ 均衡抽样打包。用法: python pack_sample.py prepared --mb 20"""
import argparse, json, random, zipfile, collections
from pathlib import Path

a = argparse.ArgumentParser(); a.add_argument("src"); a.add_argument("--mb", type=float, default=20)
a.add_argument("--out", default="midv_sample.zip"); a.add_argument("--count", type=int, default=0, help="目标张数"); x = a.parse_args()
src = Path(x.src)
rows = [json.loads(l) for l in (src/"manifest.jsonl").read_text(encoding="utf-8").splitlines()]
random.Random(1).shuffle(rows)
buckets = collections.defaultdict(list)
for r in rows: buckets[(r["view"], r["variant"])].append(r)
limit, used, chosen = x.mb*1024*1024*0.98, 0, []
while any(buckets.values()):                      # 各类别轮流取，保持均衡
    added = False
    for items in buckets.values():
        if not items: continue
        r = items.pop()
        size = sum((src/r[k]).stat().st_size for k in ("file","mask") if r.get(k)) + 600
        if used + size <= limit and (not x.count or len(chosen) < x.count): chosen.append(r); used += size; added = True
    if not added: break
with zipfile.ZipFile(x.out, "w", zipfile.ZIP_DEFLATED) as z:
    for r in chosen:
        for k in ("file","mask"):
            if r.get(k): z.write(src/r[k], r[k])
    z.writestr("manifest.jsonl", "".join(json.dumps(r, ensure_ascii=False)+"\n" for r in chosen))
print(f"{len(chosen)} 张, {Path(x.out).stat().st_size/1024/1024:.1f} MB -> {x.out}")
for k, n in sorted(collections.Counter((r["view"], r["variant"]) for r in chosen).items()): print(k, n)
