#!/usr/bin/env python3
"""MIDV-500/2019 工具：解压、预览、拉正、生成画质与显性异常样本。不改写证件信息。
  python midv_tool.py midv500_data --out prepared --frames 5
  python midv_tool.py midv500_data --out prepared --docs 01_alb --limit-docs 3
"""
import argparse, html, io, json, random, zipfile
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

def coeffs(quad, w, h):
    A, B = [], []
    for (x,y),(u,v) in zip(quad, [(0,0),(w,0),(w,h),(0,h)]):
        A += [[u,v,1,0,0,0,-x*u,-x*v], [0,0,0,u,v,1,-y*u,-y*v]]; B += [x,y]
    return np.linalg.solve(np.array(A,float), np.array(B,float))

def quality(im):
    yield "original", im, "none"
    b = io.BytesIO(); im.resize((int(im.width*.6), int(im.height*.6)), Image.LANCZOS).save(b,"JPEG",quality=55)
    yield "recompress", Image.open(b).convert("RGB"), "quality"
    yield "lowlight", ImageEnhance.Brightness(im).enhance(.55), "quality"
    yield "blur", im.filter(ImageFilter.GaussianBlur(2.5)), "quality"
    s = Image.new("RGB", (im.width, im.height + im.height//5), "black"); s.paste(im, (0, im.height//10))
    ImageDraw.Draw(s).text((12, 8), "09:41", fill="white", font_size=max(14, im.height//30))
    yield "screenshot", s, "quality"

def anomalies(card, fields, rng):
    """肉眼可见、不改变身份信息的异常"""
    w, h = card.size
    boxes = [v["quad"] for v in fields.values() if isinstance(v, dict) and "quad" in v]
    def region():
        if boxes:
            q = rng.choice(boxes); xs, ys = zip(*q)
            b = (max(0,min(xs)), max(0,min(ys)), min(w,max(xs)), min(h,max(ys)))
            if b[2]-b[0] > 8 and b[3]-b[1] > 8: return tuple(map(int,b))
        x, y = rng.randrange(w//2), rng.randrange(h//2)
        return (x, y, x+w//4, y+h//10)
    for kind in ("mosaic", "occlusion", "watermark"):
        im = card.copy(); mask = Image.new("L", card.size, 0); b = region()
        if kind == "mosaic":
            c = im.crop(b); im.paste(c.resize((max(1,c.width//12), max(1,c.height//12))).resize(c.size, Image.NEAREST), b)
        elif kind == "occlusion": ImageDraw.Draw(im).rectangle(b, fill=(20,20,20))
        else:
            layer = Image.new("L", (w*2, h*2), 0); d = ImageDraw.Draw(layer)
            for y in range(0, h*2, 110):
                for x in range(0, w*2, 260): d.text((x,y), "TEST SAMPLE", fill=255, font_size=34)
            alpha = layer.rotate(30).crop((w//2, h//2, w//2+w, h//2+h)).point(lambda v: v*90//255)
            im = Image.composite(Image.new("RGB",card.size,(90,90,90)), im, alpha)
            mask = alpha.point(lambda v: 255 if v else 0); b = None
        if b: ImageDraw.Draw(mask).rectangle(b, fill=255)
        yield kind, im, mask

def process(job):
    doc, x, out = job; views, variants = x.views.split(","), x.variants.split(",")
    key = "_".join(doc.parts[-2:]).replace(" ", "_"); done = out/"parts"/f"{key}_{x.frames}_{x.views}_{len(variants)}.jsonl"
    if done.exists(): return [json.loads(l) for l in done.read_text(encoding="utf-8").splitlines()]
    rows, thumbs = [], []
    for doc in [doc]:
        dataset = "midv2019" if "midv2019" in str(doc.resolve()).lower() else "midv500"
        templates = [p for p in (doc/"images").glob("*.tif") if not p.name.startswith(".")]
        tpl = templates[0] if templates else None
        name = tpl.stem if tpl else doc.name
        size = Image.open(tpl).size if tpl else (1012, 638)
        ann = doc/"ground_truth"/f"{name}.json"
        fields = json.loads(ann.read_text(encoding="utf-8")) if ann.exists() else {}
        k = max(1.0, 1012/size[0])                       # 模板偏小时放大，避免拉正后丢失细节
        size = (round(size[0]*k), round(size[1]*k))
        fields = {n: dict(v, quad=[[c*k for c in q] for q in v["quad"]]) if isinstance(v, dict) and "quad" in v else v for n, v in fields.items()}
        for cond in sorted(p for p in (doc/"images").iterdir() if p.is_dir()):
            frames = sorted(p for p in cond.glob("*.tif") if not p.name.startswith("."))
            if not frames: continue
            n = x.frames or len(frames); step = max(1, len(frames)//n)
            for p in frames[::step][:n]:
                gt = doc/"ground_truth"/cond.name/f"{p.stem}.json"
                if not gt.exists(): print("缺少标注:", p); continue
                try: im = Image.open(p).convert("RGB")
                except Exception as e: print("无法读取:", p, e); continue
                quad = json.loads(gt.read_text(encoding="utf-8"))["quad"]
                if not all(0 <= u <= im.width and 0 <= v <= im.height for u,v in quad): continue   # 证件超出画面
                card = im.transform(size, Image.PERSPECTIVE, coeffs(quad,*size), Image.BICUBIC)
                stem = f"{dataset}_{name}_{p.stem}"
                def save(img, view, variant, label, mask=None):
                    f = f"images/{stem}_{view}_{variant}.jpg"; img.save(out/f, quality=95)
                    m = None
                    if mask is not None: m = f"masks/{stem}_{variant}.png"; mask.save(out/m)
                    rows.append(dict(file=f, mask=m, group=name, dataset=dataset, condition=cond.name,
                                     view=view, variant=variant, label=label, source=str(p)))
                    return f
                for view, base in (("full",im), ("card",card)):
                    if view not in views: continue
                    for v, img, kind in quality(base):
                        if v not in variants: continue
                        f = save(img, view, v, "unmodified" if kind=="none" else "quality_degraded")
                        if view=="card" and v=="original": thumbs.append((f, f"{name} {cond.name}"))
                for v, img, mask in anomalies(card, fields, random.Random(f"{x.seed}{stem}")):
                    if v not in variants or "card" not in views: continue
                    thumbs.append((save(img, "card", v, "visible_anomaly", mask), v))
    tmp = done.with_suffix(".tmp"); tmp.write_text("".join(json.dumps(r,ensure_ascii=False)+"\n" for r in rows), encoding="utf-8"); tmp.replace(done)
    return rows

def main():
    a = argparse.ArgumentParser(); a.add_argument("root"); a.add_argument("--out", default="prepared")
    a.add_argument("--frames", type=int, default=3, help="每类证件每种拍摄条件抽几帧，0=全部")
    a.add_argument("--views", default="full,card"); a.add_argument("--variants", default="original,recompress,lowlight,blur,screenshot,mosaic,occlusion,watermark")
    a.add_argument("--workers", type=int, default=4)
    a.add_argument("--docs", default="", help="只处理路径包含该字符串的证件")
    a.add_argument("--limit-docs", type=int, default=0); a.add_argument("--seed", type=int, default=1)
    x = a.parse_args(); root, out = Path(x.root), Path(x.out)
    for z in (p for p in root.rglob("*.zip") if p.is_file()):   # 解压尚未解压的证件包
        target = z.with_suffix("")
        if target.exists(): continue
        try:
            with zipfile.ZipFile(z) as f:
                wrapped = all(n.startswith((z.stem+"/", "__MACOSX/")) for n in f.namelist())
                print("解压", z.name); f.extractall(z.parent if wrapped else target)
        except zipfile.BadZipFile: print("zip 不完整，请重新下载:", z)
    for d in ("images","masks"): (out/d).mkdir(parents=True, exist_ok=True)
    docs = sorted(p.parent for p in root.rglob("images") if p.is_dir() and "__MACOSX" not in p.parts)
    docs = [d for d in docs if x.docs in str(d)]
    if x.limit_docs: docs = docs[:x.limit_docs]
    from concurrent.futures import ProcessPoolExecutor
    (out/"parts").mkdir(exist_ok=True); rows = []
    with ProcessPoolExecutor(x.workers) as pool:
        for i, part in enumerate(pool.map(process, [(d, x, out) for d in docs])):
            rows += part; print(f"[{i+1}/{len(docs)}] {docs[i].parent.name if docs[i].name=='images' else docs[i].name} {len(part)} 张", flush=True)
    thumbs = [(r["file"], f'{r["group"]} {r["condition"]} {r["variant"]}') for r in rows if r["view"]=="card" and r["variant"] in ("original","mosaic","occlusion","watermark")]
    thumbs = thumbs[::max(1,len(thumbs)//600)]
    (out/"manifest.jsonl").write_text("".join(json.dumps(r,ensure_ascii=False)+"\n" for r in rows), encoding="utf-8")
    cells = "".join(f'<figure><img loading="lazy" src="{html.escape(f)}" width="320"><figcaption>{html.escape(c)}</figcaption></figure>' for f,c in thumbs[:600])
    (out/"preview.html").write_text(f'<meta charset="utf-8"><style>body{{display:flex;flex-wrap:wrap;gap:8px}}figure{{margin:0}}</style>{cells}', encoding="utf-8")
    print(f"证件类型 {len(docs)}，输出 {len(rows)} 张；打开 {out/'preview.html'} 浏览")

if __name__ == "__main__": main()
