#!/usr/bin/env python3
"""Add visible anomalies to full-view images (breaks the 'full=normal' shortcut).

Reads prepared `view=full, variant=original` rows, reads the raw annotation quad,
and adds mosaic / occlusion / watermark to the document area in the full frame.
Output has its own manifest, masks, and preview. It does not modify existing sets.
"""
import argparse, html, json, random
from pathlib import Path
from PIL import Image, ImageDraw

def main():
    a = argparse.ArgumentParser()
    a.add_argument("--prepared", default="midv500_data/prepared_v1")
    a.add_argument("--raw-root", default="midv500_data")
    a.add_argument("--manifest", default="")
    a.add_argument("--out", default="fullview")
    a.add_argument("--split", default="dev", help="dev, test, or all")
    a.add_argument("--kinds", default="mosaic,occlusion,watermark")
    a.add_argument("--classes", default="")
    a.add_argument("--limit", type=int, default=0)
    a.add_argument("--seed", type=int, default=1)
    a.add_argument("--force", action="store_true")
    x = a.parse_args()
    prep = Path(x.prepared); raw = Path(x.raw_root); out = Path(x.out)
    manifest = Path(x.manifest) if x.manifest else prep.parents[1]/"manifests/midv_prepared.jsonl"
    if not manifest.exists(): manifest = prep/"manifest.jsonl"
    rows = [json.loads(l) for l in open(manifest, encoding="utf-8")]
    rows = [r for r in rows if r.get("view") == "full" and r.get("variant") == "original"]
    if x.split != "all": rows = [r for r in rows if r.get("split") == x.split]
    if x.classes: rows = [r for r in rows if r["group"] in x.classes.split(",")]
    if x.limit: rows = rows[:x.limit]
    (out/"images").mkdir(parents=True, exist_ok=True)
    (out/"masks").mkdir(parents=True, exist_ok=True)
    if (out/"manifest.jsonl").exists() and not x.force:
        print("exists; use --force:", out/"manifest.jsonl"); return
    new = []
    for r in rows:
        src = raw / r["source_path"]
        ann = src.parents[2] / "ground_truth" / src.parent.name / (src.stem + ".json")
        if not ann.exists():
            print("missing annotation", ann); continue
        quad = json.loads(ann.read_text(encoding="utf-8"))["quad"]
        im = Image.open(prep/r["file"]).convert("RGB")
        xs, ys = zip(*quad)
        b = (max(0,int(min(xs))), max(0,int(min(ys))), min(im.width,int(max(xs))), min(im.height,int(max(ys))))
        for kind in x.kinds.split(","):
            outim = im.copy(); mask = Image.new("L", im.size, 0)
            if kind == "mosaic":
                c = outim.crop(b)
                outim.paste(c.resize((max(1,c.width//12), max(1,c.height//12))).resize(c.size, Image.NEAREST), b)
                ImageDraw.Draw(mask).rectangle(b, fill=255)
            elif kind == "occlusion":
                ImageDraw.Draw(outim).rectangle(b, fill=(20,20,20)); ImageDraw.Draw(mask).rectangle(b, fill=255)
            elif kind == "watermark":
                layer = Image.new("L", (im.width*2, im.height*2), 0); d = ImageDraw.Draw(layer)
                for y in range(0, im.height*2, 150):
                    for xx in range(0, im.width*2, 360): d.text((xx,y), "TEST SAMPLE", fill=255, font_size=42)
                alpha = layer.rotate(30).crop((im.width//2, im.height//2, im.width//2+im.width, im.height//2+im.height)).point(lambda v: v*90//255)
                outim = Image.composite(Image.new("RGB", im.size, (90,90,90)), outim, alpha)
                mask = alpha.point(lambda v: 255 if v else 0)
            else:
                continue
            stem = f"{r['group']}_{r.get('condition','')}_{kind}_full"
            fn = f"images/{stem}_{kind}.jpg"; mn = f"masks/{stem}_{kind}.png"
            outim.save(out/fn, quality=95); mask.save(out/mn)
            new.append({"case_id": f"midv_fullview:{r['group']}:{kind}", "source": "midv", "dataset": "midv500",
                        "split": r.get("split"), "format": "image", "category": r.get("category"), "doc": r.get("doc"),
                        "label": "visible_anomaly", "truth": "bad", "expected": ["review", "reject"], "kind": "fullview",
                        "variant": "full_"+kind, "condition": r.get("condition"), "view": "full", "level": "obvious",
                        "group": r["group"], "files": [fn], "file": fn, "image_path": f"{out.name}/{fn}",
                        "preview_path": f"{out.name}/{fn}", "mask": mn, "mask_path": f"{out.name}/{mn}",
                        "source_path": r["source_path"], "source_testset": None, "pair": None,
                        "prompt": "prompt_midv.txt", "is_back": False, "split_rule": "fullview anomaly generator"})
    if not new: print("no rows"); return
    (out/"manifest.jsonl").write_text("".join(json.dumps(r,ensure_ascii=False)+"\n" for r in new), encoding="utf-8")
    cells = "".join(f'<figure><img loading="lazy" src="{html.escape(r["file"])}" width="320"><figcaption>{html.escape(r["group"]+" "+r["variant"])}</figcaption></figure>' for r in new[:600])
    (out/"preview.html").write_text(f'<meta charset="utf-8"><style>body{{display:flex;flex-wrap:wrap;gap:8px}}figure{{margin:0}}</style>{cells}', encoding="utf-8")
    print(f"wrote {len(new)} full-view anomalies to {out}; preview={out/'preview.html'}")

if __name__=="__main__": main()
