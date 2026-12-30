#!/usr/bin/env python3
"""python midv_split.py check midv500
   python midv_split.py split prepared_v1 --per 1     # 按证件类型划分 dev / test"""
import argparse, json, os, random, collections
from pathlib import Path

def category(name):
    return "passport" if "passport" in name else "licence" if "drvlic" in name else "id" if "_id" in name else "other"

def check(root):
    docs = sorted(d for d in Path(root).iterdir() if (d/"images").is_dir()); bad = 0
    for d in docs:
        tif = [p for p in (d/"images").glob("*/*.tif") if not p.name.startswith(".")]
        miss = [p for p in tif if not (d/"ground_truth"/p.parent.name/(p.stem+".json")).is_file()]
        tpl = list((d/"images").glob("*.tif"))
        if len(tif) != 300 or miss or len(tpl) != 1:
            bad += 1; print("异常", d.name, "帧", len(tif), "缺标注", len(miss), "模板", len(tpl))
    print(f"证件类型 {len(docs)}，异常 {bad}，分类 {dict(collections.Counter(category(d.name) for d in docs))}")

def split(src, per, seed):
    src = Path(src); rows = [json.loads(l) for l in (src/"manifest.jsonl").read_text(encoding="utf-8").splitlines()]
    groups = collections.defaultdict(list)
    for g in sorted({r["group"] for r in rows}): groups[category(g)].append(g)
    rng = random.Random(seed); test = set()
    for gs in groups.values():                 # 每个类别约 40% 进测试集
        rng.shuffle(gs); test.update(gs[:round(len(gs)*.4)])
    for name, keep in (("dev", lambda g: g not in test), ("test", lambda g: g in test)):
        out = src.parent/f"{src.name}_{name}"; out.mkdir(exist_ok=True)
        buckets = collections.defaultdict(list)
        for r in rows:
            if keep(r["group"]): buckets[(r["group"], r["view"], r["variant"])].append(r)
        sel = [r for k in sorted(buckets) for r in rng.sample(buckets[k], min(per or len(buckets[k]), len(buckets[k])))]
        rel = lambda p: p and os.path.relpath(src/p, out)
        (out/"manifest.jsonl").write_text("".join(json.dumps(dict(r, file=rel(r["file"]), mask=rel(r.get("mask")),
            doc="midv_"+category(r["group"])), ensure_ascii=False)+"\n" for r in sel), encoding="utf-8")
        print(name, "证件类型", len({r["group"] for r in sel}), "图片", len(sel), "->", out)

a = argparse.ArgumentParser(); a.add_argument("cmd", choices=["check","split"]); a.add_argument("path")
a.add_argument("--per", type=int, default=1, help="每(证件,视图,处理)抽几张, 0=全部"); a.add_argument("--seed", type=int, default=9)
x = a.parse_args()
check(x.path) if x.cmd == "check" else split(x.path, x.per, x.seed)
