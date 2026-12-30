#!/usr/bin/env python3
"""每类只选 1 个拍摄条件、保留该帧全部 13 个变体的精简 MIDV-500 抽样。
条件在 dev/test 内按 2/3 类平衡分配；处理函数直接复用 midv_tool.py 的拉正/画质/异常逻辑。
用法: python make_lean_midv.py --out prepared_v1 --workers 4
"""
import argparse, collections, html, json, random
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from PIL import Image
from midv_tool import coeffs, quality, anomalies

ROOT = Path("midv500")
SPLIT_SEED = 9


def category(name):
    return "passport" if "passport" in name else "licence" if "drvlic" in name else "id" if "_id" in name else "other"


def class_split(classes):
    groups = collections.defaultdict(list)
    for g in sorted(classes):
        groups[category(g)].append(g)
    rng = random.Random(SPLIT_SEED)
    test = set()
    for gs in groups.values():
        rng.shuffle(gs)
        test.update(gs[:round(len(gs) * .4)])
    return sorted(test), sorted(set(classes) - test)


def first_valid(doc, cond):
    frames = sorted(p for p in cond.glob("*.tif") if not p.name.startswith("."))
    if not frames:
        return None
    w, h = Image.open(frames[0]).size
    for p in frames:
        gt = doc / "ground_truth" / cond.name / (p.stem + ".json")
        if not gt.exists():
            continue
        q = json.loads(gt.read_text(encoding="utf-8"))["quad"]
        if all(0 <= u <= w and 0 <= v <= h for u, v in q):
            return p
    return None


class Edge:
    __slots__ = ("to", "rev", "cap")
    def __init__(self, to, rev, cap):
        self.to, self.rev, self.cap = to, rev, cap


def add_edge(g, u, v, cap):
    g[u].append(Edge(v, len(g[v]), cap))
    g[v].append(Edge(u, len(g[u]) - 1, 0))


def maxflow(g, s, t):
    from collections import deque
    total = 0
    n = len(g)
    while True:
        level = [-1] * n
        level[s] = 0
        q = deque([s])
        while q:
            u = q.popleft()
            for e in g[u]:
                if e.cap > 0 and level[e.to] < 0:
                    level[e.to] = level[u] + 1
                    q.append(e.to)
        if level[t] < 0:
            return total
        it = [0] * n

        def dfs(u, f):
            if u == t:
                return f
            while it[u] < len(g[u]):
                e = g[u][it[u]]
                if e.cap > 0 and level[e.to] == level[u] + 1:
                    ret = dfs(e.to, min(f, e.cap))
                    if ret:
                        e.cap -= ret
                        g[e.to][e.rev].cap += ret
                        return ret
                it[u] += 1
            return 0

        while True:
            f = dfs(s, 10**9)
            if not f:
                break
            total += f


def assign_conditions(classes, avail, caps):
    conds = sorted({c for s in avail.values() for c in s})
    n, m = len(classes), len(conds)
    s, sink = 0, 1 + n + m
    g = [[] for _ in range(sink + 1)]
    for i, _ in enumerate(classes):
        add_edge(g, s, 1 + i, 1)
    for i, cls in enumerate(classes):
        for j, cond in enumerate(conds):
            if cond in avail[cls]:
                add_edge(g, 1 + i, 1 + n + j, 1)
    for j, cond in enumerate(conds):
        add_edge(g, 1 + n + j, sink, caps[cond])
    f = maxflow(g, s, sink)
    if f != n:
        raise SystemExit(f"条件均衡分配不可行: {f}/{n}")
    out = {}
    for i, cls in enumerate(classes):
        for e in g[1 + i]:
            if 1 + n <= e.to < 1 + n + m and e.cap == 0:
                out[cls] = conds[e.to - 1 - n]
                break
        if cls not in out:
            raise SystemExit(f"没有给 {cls} 分配条件")
    return out


def process_class(job):
    group, cond, frame_rel, out, seed = job
    doc = ROOT / group
    frame = Path(frame_rel)
    templates = [p for p in (doc / "images").glob("*.tif") if not p.name.startswith(".")]
    tpl = templates[0]
    name = tpl.stem
    size = Image.open(tpl).size
    ann = doc / "ground_truth" / f"{name}.json"
    fields = json.loads(ann.read_text(encoding="utf-8")) if ann.exists() else {}
    k = max(1.0, 1012 / size[0])
    size = (round(size[0] * k), round(size[1] * k))
    fields = {n: dict(v, quad=[[c * k for c in q] for q in v["quad"]])
              if isinstance(v, dict) and "quad" in v else v for n, v in fields.items()}

    gt = doc / "ground_truth" / cond / (frame.stem + ".json")
    quad = json.loads(gt.read_text(encoding="utf-8"))["quad"]
    im = Image.open(frame).convert("RGB")
    card = im.transform(size, Image.PERSPECTIVE, coeffs(quad, *size), Image.BICUBIC)
    stem = f"midv500_{name}_{frame.stem}"
    rows = []

    def save(img, view, variant, label, mask=None):
        f = out / "images" / f"{stem}_{view}_{variant}.jpg"
        img.save(f, quality=95)
        m = None
        if mask is not None:
            m = out / "masks" / f"{stem}_{variant}.png"
            mask.save(m)
        rows.append(dict(file=str(f.relative_to(out)), mask=str(m.relative_to(out)) if m else None,
                         group=name, dataset="midv500", condition=cond, view=view,
                         variant=variant, label=label, source=str(frame)))

    for view, base in (("full", im), ("card", card)):
        for v, img, kind in quality(base):
            save(img, view, v, "unmodified" if kind == "none" else "quality_degraded")
    for v, img, mask in anomalies(card, fields, random.Random(f"{seed}{stem}")):
        save(img, "card", v, "visible_anomaly", mask)
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="prepared_v1")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--seed", type=int, default=1)
    args = ap.parse_args()
    out = Path(args.out)
    if out.exists():
        raise SystemExit(f"输出目录已存在: {out}（不删除，请换 --out）")
    classes = sorted(p.name for p in ROOT.iterdir() if (p / "images").is_dir())
    test_cls, dev_cls = class_split(classes)
    print(f"测试类 {len(test_cls)}，开发类 {len(dev_cls)}")

    avail = {}
    frames = {}
    for cls in classes:
        doc = ROOT / cls
        conds = sorted(p for p in (doc / "images").iterdir() if p.is_dir())
        avail[cls] = set()
        frames[cls] = {}
        for cond in conds:
            p = first_valid(doc, cond)
            if p is not None:
                avail[cls].add(cond.name)
                frames[cls][cond.name] = str(p)

    mapping = {}
    for split, cls_list, cap in (("test", test_cls, 2), ("dev", dev_cls, 3)):
        caps = {c: cap for c in sorted({x for s in avail.values() for x in s})}
        assigned = assign_conditions(cls_list, avail, caps)
        for cls, cond in assigned.items():
            mapping[cls] = dict(split=split, category=category(cls), condition=cond,
                                frame=frames[cls][cond])
        print(split, collections.Counter(assigned.values()))

    out.mkdir(parents=True)
    (out / "images").mkdir()
    (out / "masks").mkdir()
    (out / "condition_map.json").write_text(json.dumps({
        "split_seed": SPLIT_SEED, "test_classes": test_cls, "dev_classes": dev_cls,
        "assignment": mapping}, ensure_ascii=False, indent=1), encoding="utf-8")

    jobs = [(cls, mapping[cls]["condition"], mapping[cls]["frame"], out, args.seed) for cls in classes]
    rows = []
    with ProcessPoolExecutor(args.workers) as pool:
        for i, part in enumerate(pool.map(process_class, jobs), 1):
            rows += part
            print(f"[{i}/{len(jobs)}] {jobs[i-1][0]} {jobs[i-1][1]} {len(part)} 张", flush=True)

    (out / "manifest.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    thumbs = [(r["file"], f'{r["group"]} {r["condition"]} {r["variant"]}')
              for r in rows if r["view"] == "card" and r["variant"] in ("original", "mosaic", "occlusion", "watermark")]
    steps = max(1, len(thumbs) // 600)
    thumbs = thumbs[::steps][:600]
    cells = "".join(f'<figure><img loading="lazy" src="{html.escape(f)}" width="320"><figcaption>{html.escape(c)}</figcaption></figure>' for f, c in thumbs)
    (out / "preview.html").write_text(
        f'<meta charset="utf-8"><style>body{{display:flex;flex-wrap:wrap;gap:8px}}figure{{margin:0}}</style>{cells}', encoding="utf-8")
    print(f"证件类型 {len(classes)}，输出 {len(rows)} 张；打开 {out/'preview.html'} 浏览")


if __name__ == "__main__":
    main()
