#!/usr/bin/env python3
"""按测试矩阵补齐样本: PDF L9、图像 L9、补充攻击。  python tools/matrix.py --out data/matrix"""
import argparse, io, json, random
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from pypdf import PdfReader, PdfWriter
from pypdf.generic import NameObject
import gen, gen_id, id_pro, poa, fields

PDF_L9 = [("bank","edit","direct","addr"),("bank","overlay","reprint","name"),("bank","rebuild","scan","total"),
          ("electricity","edit","reprint","total"),("electricity","overlay","scan","addr"),("electricity","rebuild","direct","name"),
          ("tax","edit","scan","name"),("tax","overlay","direct","date"),("tax","rebuild","reprint","addr")]
IMG_L9 = gen.IMG_L9

def force(rng, rec, field):
    new = dict(rec)
    if field == "name": new["name"] = rng.choice([n for n in fields.DATA[rec["region"]]["names"] if n != rec["name"]])
    elif field == "addr":
        while new["addr"] == rec["addr"]: new["addr"] = fields.address(rng, rec["region"])
    elif field == "date": new["date"] = "2027-01-15"
    else: new["total"] = round(rec["total"]*rng.uniform(1.6,2.8),2)
    return new, (f'{new["cur"]} {new["total"]:,.2f}' if field == "total" else new[field])

def replace_content(orig, new_pdf):
    """直接替换页面内容流(增量保存)"""
    src = PdfReader(io.BytesIO(new_pdf)).pages[0]; w = PdfWriter(io.BytesIO(orig), incremental=True); p = w.pages[0]
    p[NameObject("/Resources")] = src["/Resources"].clone(w)
    p[NameObject("/Contents")] = w._add_object(src["/Contents"].clone(w))
    b = io.BytesIO(); w.write(b); return b.getvalue()

def build(out, seed):
    out = Path(out); rows = []
    for d in ("pdf","img","mask","ai_tasks"): (out/d).mkdir(parents=True, exist_ok=True)
    def log(file, group, label, forgery, **kw):
        rows.append(dict(file=file, group=group, label=label, forgery=forgery if label=="forged" else None, **kw))
    for ri, region in enumerate(gen.R):
        for k, (doc, how, save, field) in enumerate(PDF_L9, 1):
            sid = f"{region}_P{k}"; rng = random.Random(f"{seed}{sid}")
            rec = poa.record(rng, region, doc); rec["style"] = (ri+k)%5; layout = (ri+k)%4
            good, boxes = poa.draw(rec, layout); new, shown = force(rng, rec, field)
            if how == "edit": bad = replace_content(good, poa.draw(new, layout)[0])
            elif how == "overlay": bad = poa.patch(good, rec, boxes, field, shown)[0]
            else:
                if field == "total":           # 整份重建时让明细与合计自洽
                    f = new["total"]/sum(new["items"]); new["items"] = [round(v*f,2) for v in new["items"]]; new["total"] = round(sum(new["items"]),2)
                bad = poa.draw(new, layout, rng.choice(["SpecimenEngine 1.0","GenericPDFLib 2.3"]))[0]
            for label, data in (("genuine",good), ("forged",bad)):
                name = f"pdf/{sid}_{label}.pdf"; (out/name).write_bytes(gen.save_as(data, save))
                log(name, sid, label, "full_generated" if how=="rebuild" else f"pdf_{how}", doc=doc, save=save, field=field)

    def emit(sid, label, forgery, img, mask, pp, cap, doc):
        img2, m2 = gen.capture(img, mask, cap, random.Random(f"{seed}{sid}c"))
        p, m2 = gen.post(img2, m2, pp, out/"img"/f"{sid}_{label}"); mp = None
        if m2.getbbox(): mp = f"mask/{sid}.png"; m2.save(out/mp)
        log(f"img/{p.name}", sid, label, forgery, doc=doc, post=pp, capture=cap, mask=mp)

    for i in range(4):
        for k, (doc, how, pp, cap) in enumerate(IMG_L9, 1):
            sid = f"I{k}_{i}"; rng = random.Random(f"{seed}{sid}"); region = list(gen.R)[(i+k)%5]
            if doc == "bill":
                rec = poa.record(rng, region, "water"); rec["style"] = (i+k)%5
                data, bx = poa.draw(rec, (i+k)%4); base = gen.paper(gen.render(data), sid)
                x,y,size,_,_,w = bx["name"]; box = [int(v*2) for v in (x-1, y-size, x+w+20, y+3)]; key = "name"
                value = force(rng, rec, "name")[0]["name"]
            else:
                rec = gen_id.record(rng); kind = "id" if doc == "id" else ("passport" if i%2 else "license")
                base, bx = id_pro.draw(rec, kind, (i+k)%4); box = bx["surname"]; key = "surname"
                value = rng.choice([v[0] for v in gen_id.NAMES if v[0] != rec["surname"]])
            _, mask = gen.img_edit(rng, base, {}, {key: value}, key, box)
            empty = Image.new("L", base.size, 0)
            emit(sid, "genuine", None, base, empty, pp, cap, doc)
            edited = gen.img_edit(rng, base, {}, {key: value}, key, box)[0]
            if how == "edit": emit(sid, "forged", "local_edit", edited, mask, pp, cap, doc)
            elif how == "recapture": emit(sid, "forged", "recapture_sim", gen.recapture(base), empty, pp, cap, doc)
            else:
                base.save(out/"ai_tasks"/f"{sid}_input.png"); mask.save(out/"ai_tasks"/f"{sid}_mask.png")
                (out/"ai_tasks"/f"{sid}.json").write_text(json.dumps(dict(sid=sid, region=region, doc=doc, post=pp, capture=cap, seed=seed,
                    prompt=f"Fictional SPECIMEN test document. Replace only the text inside the masked area with: {value}. Keep font and background."), ensure_ascii=False), encoding="utf-8")

    # 补充攻击
    for i in range(8):
        rng = random.Random(f"{seed}x{i}"); rec = gen_id.record(rng)
        base, bx = id_pro.draw(rec, ["id","license"][i%2], i%4); empty = Image.new("L", base.size, 0)
        # 1 悬浮拼接: 过亮的卡片硬贴到暗背景上，无阴影
        g = np.random.default_rng(i).normal((95,75,60), 14, (base.height+260, base.width+260, 3))
        desk = Image.fromarray(np.clip(g,0,255).astype("uint8"))
        natural = desk.copy(); natural.paste((25,20,16), (142,144,142+base.width,144+base.height)); natural = natural.filter(ImageFilter.GaussianBlur(8))
        natural.paste(base.point(lambda v: int(v*.82)), (130,130))
        floating = desk.copy(); floating.paste(base.point(lambda v: min(255,int(v*1.08))), (130,130))
        m = Image.new("L", desk.size, 0); ImageDraw.Draw(m).rectangle([130,130,130+base.width,130+base.height], fill=255)
        emit(f"float_{i}", "genuine", None, natural, Image.new("L",desk.size,0), "original", "flat", "float")
        emit(f"float_{i}", "forged", "floating", floating, m, "original", "flat", "float")
        # 2 复制粘贴: 用姓名区域覆盖证件号区域
        src, dst = bx["surname"], bx["number"]; bad = base.copy(); bad.paste(base.crop(src), (dst[0],dst[1]))
        m = empty.copy(); ImageDraw.Draw(m).rectangle([dst[0],dst[1],dst[0]+src[2]-src[0],dst[1]+src[3]-src[1]], fill=255)
        emit(f"copymove_{i}", "genuine", None, base, empty, "original", "flat", "copymove")
        emit(f"copymove_{i}", "forged", "copy_move", bad, m, "original", "flat", "copymove")
        # 3 元数据: 画面相同，仅伪造件带编辑软件标记
        for label in ("genuine","forged"):
            name = f"img/exif_{i}_{label}.jpg"; ex = Image.Exif()
            ex[305] = "TestImageEditor 1.0" if label=="forged" else "TestCamera 1.0"; base.save(out/name, quality=92, exif=ex)
            log(name, f"exif_{i}", label, "exif_editor", doc="exif")
    (out/"manifest.jsonl").write_text("".join(json.dumps(r,ensure_ascii=False)+"\n" for r in rows), encoding="utf-8")
    print("文件", len(rows), "待处理 AI 任务", len(list((out/"ai_tasks").glob("*.json"))))

if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--out", default="data/matrix"); a.add_argument("--seed", type=int, default=5)
    x = a.parse_args(); build(x.out, x.seed)
