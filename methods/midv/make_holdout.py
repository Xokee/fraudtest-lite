#!/usr/bin/env python3
"""Create a new true-only MIDV holdout from different capture conditions.

For every class, picks 2 conditions other than the condition used by prepared_v1,
takes one valid frame per condition, and stores original full+card pairs. It does
NOT modify the existing dev/test sets and does NOT include labels in model inputs.
"""
import argparse, html, json, random
from pathlib import Path
import numpy as np
from PIL import Image
from midv_tool import coeffs

def main():
    a = argparse.ArgumentParser()
    a.add_argument("--prepared", default="midv500_data/prepared_v1")
    a.add_argument("--raw-root", default="midv500_data")
    a.add_argument("--out", default="holdout_true")
    a.add_argument("--conditions", type=int, default=2)
    a.add_argument("--classes", default="")
    a.add_argument("--limit", type=int, default=0)
    a.add_argument("--force", action="store_true")
    x = a.parse_args()
    prep = Path(x.prepared); raw = Path(x.raw_root); out = Path(x.out)
    cmap = json.load(open(prep/"condition_map.json", encoding="utf-8"))["assignment"]
    all_conds = sorted({v["condition"] for v in cmap.values()})
    classes = sorted(cmap)
    if x.classes: classes = [c for c in classes if c in x.classes.split(",")]
    if x.limit: classes = classes[:x.limit]
    (out/"images").mkdir(parents=True, exist_ok=True)
    if (out/"manifest.jsonl").exists() and not x.force:
        print("exists; use --force:", out/"manifest.jsonl"); return
    rows = []
    for cls in classes:
        doc = raw/"midv500"/cls; tpls = sorted((doc/"images").glob("*.tif"))
        if not tpls: print("no template", cls); continue
        tpl = tpls[0]; size0 = Image.open(tpl).size
        k = max(1.0, 1012/size0[0]); size = (round(size0[0]*k), round(size0[1]*k))
        current = cmap[cls]["condition"]
        picks = [c for c in all_conds if c != current][:x.conditions]
        for cond in picks:
            frames = sorted((doc/"images"/cond).glob("*.tif"))
            for p in frames:
                gt = doc/"ground_truth"/cond/(p.stem + ".json")
                if not gt.exists(): continue
                im = Image.open(p).convert("RGB")
                quad = json.loads(gt.read_text(encoding="utf-8"))["quad"]
                if not all(0 <= u <= im.width and 0 <= v <= im.height for u,v in quad): continue
                card = im.transform(size, Image.PERSPECTIVE, coeffs(quad, *size), Image.BICUBIC)
                for view, img in (("full", im), ("card", card)):
                    stem = f"{cls}_{cond}_{p.stem}_{view}_original"
                    fn = f"images/{stem}.jpg"; img.save(out/fn, quality=95)
                    rows.append({"case_id": f"holdout_true:{cls}:{cond}:{p.stem}:{view}", "source": "midv", "dataset": "midv500",
                                 "split": "holdout", "format": "image", "category": cmap[cls]["category"], "doc": cmap[cls]["category"],
                                 "label": "unmodified", "truth": "good", "expected": ["pass"], "kind": "genuine",
                                 "variant": "original", "condition": cond, "view": view, "level": "-", "group": cls,
                                 "files": [fn], "file": fn, "image_path": f"{out.name}/{fn}", "preview_path": f"{out.name}/{fn}",
                                 "mask": None, "mask_path": None, "source_path": str(p.relative_to(raw)),
                                 "source_testset": "holdout_true", "pair": None, "prompt": "prompt_midv.txt",
                                 "is_back": False, "split_rule": "2 conditions per class not used by prepared_v1"})
                break  # one valid frame per condition
    if not rows: print("no rows"); return
    (out/"manifest.jsonl").write_text("".join(json.dumps(r,ensure_ascii=False)+"\n" for r in rows), encoding="utf-8")
    cells = "".join(f'<figure><img loading="lazy" src="{html.escape(r["file"])}" width="260"><figcaption>{html.escape(r["group"]+" "+r["condition"]+" "+r["view"])}</figcaption></figure>' for r in rows[:600] if r["view"]=="card")
    (out/"preview.html").write_text(f'<meta charset="utf-8"><style>body{{display:flex;flex-wrap:wrap;gap:8px}}figure{{margin:0}}</style>{cells}', encoding="utf-8")
    print(f"wrote {len(rows)} images ({len(classes)} classes) to {out}; preview={out/'preview.html'}")

if __name__=="__main__": main()
