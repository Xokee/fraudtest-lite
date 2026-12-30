#!/usr/bin/env python3
"""合并数据目录为匿名测试集: python tools/build_testset.py data/poa data/idpro data/idrules --out testset"""
import argparse, json, random, shutil, collections
from pathlib import Path

def level(r, fmt):
    """单件可检测性: rule 规则可查 / visual 需看图 / reference 单件无法判断 / obvious 明显异常"""
    f = r.get("forgery") or r.get("variant")
    if f in ("full_generated","consistent","signature_swap"): return "reference"
    if f in ("mosaic","occlusion","watermark"): return "obvious"
    if f in ("viz_only","expiry_extend","mrz_checkdigit","exif_editor"): return "rule"
    if f in ("pdf_edit","pdf_overlay"): return "rule" if r.get("save") == "direct" else "visual"
    if f == "local_edit" and (fmt == "pdf" or r.get("field") == "total"): return "rule"
    return "visual"

a = argparse.ArgumentParser(); a.add_argument("dirs", nargs="+"); a.add_argument("--out", default="testset")
a.add_argument("--per-kind", type=int, default=0, help="每个(来源,格式,类型)最多抽几个, 0=全部"); x = a.parse_args()
cases = []
for d in map(Path, x.dirs):
    rows = [json.loads(l) for l in (d/"manifest.jsonl").read_text(encoding="utf-8").splitlines()]
    backs = {(r["group"], r.get("post")): r["file"] for r in rows if r.get("doc") == "id_back"}
    for r in rows:
        if r.get("doc") == "id_back": continue
        files = [d/r["file"]]; b = backs.get((r["group"], r.get("post")))
        if r.get("doc") == "id" and b: files.append(d/b)
        bad = r["label"] in ("forged","visible_anomaly"); fmt = "pdf" if files[0].suffix == ".pdf" else "image"
        kind = (r.get("forgery") or r.get("variant")) if bad or r["label"] == "quality_degraded" else "genuine"
        expected = ["review","reject"] if bad else (["pass","retake"] if r["label"] == "quality_degraded" else ["pass"])
        cases.append(dict(files=files, truth="bad" if bad else "good", expected=expected, kind=kind, source=d.name,
            format=fmt, level=level(r,fmt) if bad else "-",
            pair=f'{d.name}/{r["group"]}/{fmt}/{r.get("post","")}/{r.get("source","")}/{r.get("view","")}'))
random.Random(11).shuffle(cases)
if x.per_kind:
    seen = collections.Counter(); keep = []
    for c in cases:
        k = (c["source"], c["format"], c["kind"])
        if seen[k] < x.per_kind: keep.append(c); seen[k] += 1
    cases = keep
out = Path(x.out)
if (out/"blind").exists(): raise SystemExit("输出目录已存在，请换一个 --out")
(out/"blind").mkdir(parents=True)
with open(out/"key.jsonl","w",encoding="utf-8") as key:
    for i,c in enumerate(cases):
        names = []
        for j,f in enumerate(c.pop("files")):
            n = f"{i:05d}_{j}{f.suffix}"; shutil.copy(f, out/"blind"/n); names.append(n)
        key.write(json.dumps(dict(id=f"{i:05d}", files=names, **c), ensure_ascii=False)+"\n")
print("案例数", len(cases))
