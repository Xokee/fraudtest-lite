#!/usr/bin/env python3
"""虚构地址证明样本生成器（仅用于检测系统测试）。
所有机构、人名、地址、证件均为虚构，页面固定带 SPECIMEN 水印。
  python gen.py all --out dataset --n 1
  python gen.py apply-ai --out dataset   # 合成外部图像模型返回的 AI 重绘结果
"""
import argparse, io, json, random, shutil, subprocess, datetime as dt
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance
from pypdf import PdfReader, PdfWriter
from pypdf.generic import NameObject
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
import pypdfium2 as pdfium
from reportlab.graphics.barcode import code128
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.graphics import renderPDF

FONT_PATHS = ["/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc", "C:/Windows/Fonts/msyh.ttc",
              "/System/Library/Fonts/STHeiti Light.ttc"]
import os
FONT = os.environ.get("FRAUDKIT_FONT") or next((p for p in FONT_PATHS if Path(p).exists()), None)
if not FONT: raise SystemExit("找不到中文 TrueType 字体，请在 FONT_PATHS 中添加路径")
pdfmetrics.registerFont(TTFont("CJK", FONT, subfontIndex=0))
W, H, SCALE = 595, 842, 2.0

# 地区配置：机构与地址全部虚构
R = {
 "CN": dict(cur="CNY", org="示例", names=["张测试","李样本","王虚构"],
   addr=["示例市样本区测试路{n}号{m}室"],
   t=dict(bank="银行账户对账单", utility="水电费缴费通知单", other="税费缴纳证明",
     name="户名", addr="地址", date="出单日期", date_col="日期", desc="摘要", amt="金额", bal="余额", open="期初余额", due="应缴金额", items=["工资","转账","缴费","消费"])),
 "TW": dict(cur="TWD", org="範例", names=["陳測試","林樣本","黃虛構"],
   addr=["範例市樣本區測試路{n}號{m}樓"],
   t=dict(bank="銀行存款對帳單", utility="水電費繳費通知單", other="稅款繳納證明",
     name="戶名", addr="地址", date="製單日期", date_col="日期", desc="摘要", amt="金額", bal="結餘", open="期初結餘", due="應繳金額", items=["薪資","轉帳","繳費","消費"])),
 "HK": dict(cur="HKD", org="Specimen 樣本", names=["CHAN Test 陳測試","WONG Sample 黃樣本"],
   addr=["Flat {m}, {n} Sample Road 樣本道, Testville"],
   t=dict(bank="Bank Statement 銀行結單", utility="Utility Bill 水電費單", other="Tax Demand Note 稅單",
     name="Name 姓名", addr="Address 地址", date="Issue date 發出日期", date_col="Date 日期", desc="Details 摘要", amt="Amount 金額", bal="Balance 結餘", open="Opening balance 承上結餘", due="Amount due 應繳金額", items=["Salary 薪金","Transfer 轉賬","Bill 繳費","Purchase 消費"])),
 "SG": dict(cur="SGD", org="Specimen", names=["TAN Test Wei","Sample Kumar","Demo Nur Aisyah"],
   addr=["Blk {n} Sample Avenue #{m}, Testland 000000"],
   t=dict(bank="Statement of Account", utility="Utilities Bill", other="Notice of Assessment",
     name="Name", addr="Address", date="Statement date", date_col="Date", desc="Description", amt="Amount", bal="Balance", open="Opening balance", due="Amount due", items=["Salary","Transfer","Bill payment","Purchase"])),
 "MY": dict(cur="MYR", org="Contoh", names=["Ahmad Contoh bin Ujian","LIM Sample Mei","Priya Demo"],
   addr=["No. {n}, Jalan Contoh {m}, Taman Ujian, 00000 Bandar Sampel"],
   t=dict(bank="Penyata Akaun / Statement", utility="Bil Utiliti / Utility Bill", other="Notis Taksiran / Tax Notice",
     name="Nama / Name", addr="Alamat / Address", date="Tarikh / Date", date_col="Tarikh", desc="Butiran / Details", amt="Amaun", bal="Baki", open="Baki awal / Opening", due="Jumlah perlu dibayar / Due", items=["Gaji","Pindahan","Bayaran bil","Belian"])),
}

def make_record(rng, region, doc):
    c = R[region]
    d = dt.date(2026, rng.randint(7, 11), rng.randint(10, 27))
    bal = opening = rng.randint(5000, 50000) + rng.randint(0, 99)/100
    rows = []
    for i in range(6):
        k = rng.randrange(4)
        amt = round(rng.uniform(50, 3000), 2) * (1 if k == 0 or doc != "bank" else -1)
        bal = round(bal + amt, 2)
        en = region in ("SG","MY"); zh_t = region in ("TW","HK")
        label = c["t"]["items"][k] if doc=="bank" else (("Usage charge" if doc=="utility" else "Assessed item") if en else (("用量費用" if doc=="utility" else "稅項") if zh_t else ("用量费用" if doc=="utility" else "税项")))+f" {i+1}"
        rows.append([str(d - dt.timedelta(days=18 - i*3)), label, amt, bal])
    return dict(style=rng.randrange(3), region=region, doc=doc, name=rng.choice(c["names"]),
                addr=rng.choice(c["addr"]).format(n=rng.randint(1, 300), m=rng.randint(2, 30)),
                date=str(d), opening=opening, rows=rows,
                acct=f"TEST-{rng.randint(10**7, 10**8-1)}", total=round(sum(r[2] for r in rows), 2))

PAL = [((16,60,110),(233,240,248),(230,160,40)),   # 主色, 浅底, 强调色
       ((0,105,92),(232,244,241),(240,120,80)),
       ((110,35,60),(248,237,240),(70,130,180))]
EXTRA = {"CN":("账单摘要","用量趋势","本单为虚构测试样本，不具任何效力"), "TW":("帳單摘要","用量趨勢","本單為虛構測試樣本，不具任何效力"),
         "HK":("Summary 摘要","Usage 用量","Fictional test specimen 虛構測試樣本"), "SG":("Summary","Usage history","Fictional test specimen. Not valid for any purpose."),
         "MY":("Ringkasan / Summary","Penggunaan / Usage","Spesimen rekaan / Fictional test specimen")}
BRAND = {"bank":["Aurora","Harbourleaf","Kestrel"], "utility":["BrightGrid","ClearStream","Lumen"], "other":["Civic","Meridian","Northfield"]}

def xpos(rec):   # 版式 1 把地址块放右侧，其余放左侧
    return (310, 40) if rec["style"] == 1 else (40, 385)

def layout(rec):
    c, t = R[rec["region"]], R[rec["region"]]["t"]; ax, mx = xpos(rec)
    org = {"bank": " Bank", "utility": " Utilities", "other": " Revenue Office"}[rec["doc"]]
    L = [(92,45,18,c["org"]+" "+BRAND[rec["doc"]][rec["style"]]+org,None), (92,66,11,t[rec["doc"]],None),
         (ax+10,122,8,t["name"],None), (ax+10,138,11,rec["name"],"name"),
         (ax+10,156,8,t["addr"],None), (ax+10,172,9,rec["addr"],"addr"),
         (mx+10,126,8,t["date"],None), (mx+90,126,9,rec["date"],"date"),
         (mx+10,148,8,"Ref",None), (mx+90,148,9,rec["acct"],None),
         (40,214,10,EXTRA[rec["region"]][0],None)]
    if rec["doc"] == "bank":
        L += [(50,236,8,t["open"],None), (50,254,13,f'{c["cur"]} {rec["opening"]:,.2f}',None),
              (310,236,8,t["bal"],None), (310,254,13,f'{c["cur"]} {rec["rows"][-1][3]:,.2f}',None)]
    else:
        L += [(50,236,8,t["due"],None), (50,256,16,f'{c["cur"]} {rec["total"]:,.2f}',"total")]
    y = 296
    for x, h in ((48,t["date_col"]), (150,t["desc"]), (350,t["amt"])): L.append((x,y,9,h,None))
    if rec["doc"] == "bank": L.append((460,y,9,t["bal"],None))
    for i, (d, desc, a, b) in enumerate(rec["rows"]):
        y += 22
        L += [(48,y,9,d,None), (150,y,9,desc,None), (350,y,9,f"{a:,.2f}",f"amt{i}")]
        if rec["doc"] == "bank": L.append((460,y,9,f"{b:,.2f}",None))
    if rec["doc"] == "utility": L.append((40,478,10,EXTRA[rec["region"]][1],None))
    L.append((40,800,8,EXTRA[rec["region"]][2],None))
    return L

def bg_color(rec, key):
    main, light, _ = PAL[rec["style"]]
    if key.startswith("amt"): return light if int(key[3:]) % 2 else (255,255,255)
    if key in ("total","name","addr","date"): return light
    return (255,255,255)

def decor(c, rec):
    main, light, acc = PAL[rec["style"]]; st_ = rec["style"]; ax, mx = xpos(rec)
    rgb = lambda v: [x/255 for x in v]
    def box(x, y, w, h, col, r=0):
        c.setFillColorRGB(*rgb(col)); c.roundRect(x, H-y-h, w, h, r, stroke=0, fill=1)
    c.saveState(); c.setStrokeColorRGB(*rgb(light)); c.setLineWidth(0.5)     # 装饰底纹
    for k in range(14):
        p = c.beginPath(); p.moveTo(0, 90+k*7)
        for x in range(0, W+40, 40): p.curveTo(x+13, 90+k*7+22, x+27, 90+k*7-22, x+40, 90+k*7)
        c.drawPath(p)
    c.restoreState()
    box(0, 0, W, 86 if st_ != 2 else 80, main); box(0, 86 if st_ != 2 else 80, W, 4, acc)
    c.setFillColorRGB(*rgb(acc)); c.circle(60, H-48, 20, stroke=0, fill=1)   # 虚构 Logo
    c.setFillColorRGB(1,1,1)
    if st_ == 0: c.circle(66, H-42, 9, stroke=0, fill=1)
    elif st_ == 1: c.rect(50, H-58, 20, 8, stroke=0, fill=1); c.rect(56, H-46, 8, 10, stroke=0, fill=1)
    else:
        p = c.beginPath(); p.moveTo(60,H-34); p.lineTo(74,H-58); p.lineTo(46,H-58); p.close(); c.drawPath(p, stroke=0, fill=1)
    box(ax, 108, 250 if st_ != 1 else 260, 76, light, 6); box(mx, 108, 170 if st_ != 1 else 240, 52, light, 6)
    box(40, 222, 515, 46, light, 6); box(40, 282, 515, 20, main)
    for i in range(6):
        if i % 2: box(40, 306+i*22, 515, 22, light)
    c.setStrokeColorRGB(*rgb(main)); c.line(40, H-438, 555, H-438)
    if rec["doc"] == "utility":
        vals = [abs(r[2]) for r in rec["rows"]]
        for i, v in enumerate(vals):
            box(60+i*62, 580-80*v/max(vals), 30, 80*v/max(vals), acc if i == 5 else main)
    code128.Code128(rec["acct"], barHeight=28, barWidth=0.9).drawOn(c, 30, H-755)
    q = QrCodeWidget("SPECIMEN-TEST-ONLY " + rec["acct"]); x0,y0,x1,y1 = q.getBounds()
    d = Drawing(62, 62, transform=[62/(x1-x0),0,0,62/(y1-y0),0,0]); d.add(q); renderPDF.draw(d, c, 493, H-760)
    box(0, 812, W, 30, main)

def tamper(rng, rec, field):
    """返回 (新记录, 被改动的 key 列表)。金额改动故意不更新余额/合计"""
    new = json.loads(json.dumps(rec))
    if field == "addr":
        while new["addr"] == rec["addr"]:
            new["addr"] = rng.choice(R[rec["region"]]["addr"]).format(n=rng.randint(1,300), m=rng.randint(2,30))
        return new, ["addr"]
    if field == "name":
        new["name"] = rng.choice([n for n in R[rec["region"]]["names"] if n != rec["name"]])
        return new, ["name"]
    i = rng.randrange(6)
    new["rows"][i][2] = round(new["rows"][i][2] * rng.uniform(2, 6), 2)
    return new, [f"amt{i}"]

def rebuild(rec):
    """整份生成：让余额和合计与改动保持自洽"""
    bal = rec["opening"]
    for r in rec["rows"]:
        bal = round(bal + r[2], 2); r[3] = bal
    rec["total"] = round(sum(r[2] for r in rec["rows"]), 2)
    return rec

def pdf_bytes(rec, producer="SpecimenStatementEngine 1.0"):
    buf = io.BytesIO(); c = canvas.Canvas(buf, pagesize=(W, H))
    c.setProducer(producer); c.setCreator(producer)
    decor(c, rec)
    c.saveState(); c.setFillAlpha(0.16); c.setFillGray(0.3); c.setFont("CJK", 40)
    c.translate(W/2, H/2-100); c.rotate(35); c.drawCentredString(0, 0, "SPECIMEN 虚构测试样本"); c.restoreState()
    for x, y, s, text, _ in layout(rec):
        white = y < 90 or y == 296
        c.setFillColorRGB(1,1,1) if white else c.setFillColorRGB(0.1,0.1,0.12)
        c.setFont("CJK", s); c.drawString(x, H-y, text)
    c.save(); return buf.getvalue()

def boxes(rec, keys):
    return [[x-2, y-s, x+pdfmetrics.stringWidth(text,"CJK",s)+4, y+4]
            for x, y, s, text, k in layout(rec) if k in keys]

def write(w):
    b = io.BytesIO(); w.write(b); return b.getvalue()

def edit_text(orig, new_rec):
    """增量保存，替换页面内容流"""
    src = PdfReader(io.BytesIO(pdf_bytes(new_rec))).pages[0]
    w = PdfWriter(io.BytesIO(orig), incremental=True); p = w.pages[0]
    for k in ("/Resources", "/Contents"):
        obj = src[k].clone(w)
        p[NameObject(k)] = obj if k == "/Resources" else w._add_object(obj)
    return write(w)

def overlay(orig, rec, new_rec, keys):
    """增量保存，白块遮盖后叠加新文字"""
    buf = io.BytesIO(); c = canvas.Canvas(buf, pagesize=(W, H))
    old = boxes(rec, keys)
    new = [it for it in layout(new_rec) if it[4] in keys]
    for (x0,y0,x1,y1), (x,y,s,text,_) in zip(old, new):
        x1 = max(x1, x+pdfmetrics.stringWidth(text,"CJK",s)+4)
        c.setFillColorRGB(*[v/255 for v in bg_color(rec, keys[0])]); c.rect(x0, H-y1+1, x1-x0, y1-y0-2, stroke=0, fill=1)
        c.setFillColorRGB(0.1,0.1,0.12); c.setFont("CJK", s); c.drawString(x, H-y, text)
    c.save()
    w = PdfWriter(io.BytesIO(orig), incremental=True)
    w.pages[0].merge_page(PdfReader(io.BytesIO(buf.getvalue())).pages[0])
    return write(w)

def render(data):
    return pdfium.PdfDocument(data)[0].render(scale=SCALE).to_pil().convert("RGB")

def save_as(data, mode):
    if mode == "direct": return data
    if mode == "reprint":                      # 模拟“打印为 PDF”：重写并丢弃历史版本
        if shutil.which("gs"):
            return subprocess.run(["gs","-q","-dNOPAUSE","-dBATCH","-sDEVICE=pdfwrite","-sOutputFile=-","-"],
                                  input=data, capture_output=True, check=True).stdout
        w = PdfWriter(); w.add_page(PdfReader(io.BytesIO(data)).pages[0]); return write(w)
    img = render(data).rotate(0.4, fillcolor="white").filter(ImageFilter.GaussianBlur(0.4))
    j = io.BytesIO(); img.save(j, "JPEG", quality=75); j.seek(0)
    from reportlab.lib.utils import ImageReader
    b = io.BytesIO(); c = canvas.Canvas(b, pagesize=(W,H)); c.drawImage(ImageReader(j),0,0,W,H); c.save()
    return b.getvalue()

def paper(img, sid):
    a = np.array(img, float); h, w = a.shape[:2]
    g = np.random.default_rng(sum(map(ord, sid)))
    a *= np.linspace(1.0, 0.93, w)[None, :, None] * np.array([1.0, 0.995, 0.975])
    a += g.normal(0, 3.5, (h, w, 1))
    return Image.fromarray(np.clip(a,0,255).astype("uint8"))

def id_card(rng, region):
    """完全虚构的卡片版式，不仿制任何真实证件"""
    rec = make_record(rng, region, "bank"); t = R[region]["t"]
    img = Image.new("RGB", (1000, 630), (232, 240, 236)); d = ImageDraw.Draw(img)
    f = lambda s: ImageFont.truetype(FONT, s)
    for k in range(40):
        d.line([(x, 100+k*14+18*np.sin(x/45+k*0.4)) for x in range(0,1001,8)], fill=(205,222,218), width=1)
    d.rectangle([0,0,1000,100], fill=(50,90,110))
    d.text((30,28), "虚构国测试卡 SPECIMEN - NOT A REAL ID", font=f(36), fill="white")
    d.rectangle([40,150,300,480], fill=(190,200,205)); d.ellipse([110,200,230,320], fill=(120,130,140))
    d.rectangle([90,340,250,480], fill=(120,130,140))
    bx = {}
    for i, (k, label, val) in enumerate([("name",t["name"],rec["name"]), ("addr",t["addr"],rec["addr"]),
                                         ("date","Date",rec["date"]), ("no","No.",rec["acct"])]):
        y = 160 + i*100
        d.text((340,y), label, font=f(22), fill=(80,80,80)); d.text((340,y+32), val, font=f(26), fill="black")
        bx[k] = (340, y+30, 340+int(d.textlength(val, font=f(26)))+6, y+64)
    return img, rec, bx

def img_edit(rng, img, rec, new, key, box):
    out = img.copy(); d = ImageDraw.Draw(out)
    x0,y0,x1,y1 = box
    val = new["rows"][int(key[3:])][2] if key.startswith("amt") else new[key]
    val = f"{val:,.2f}" if key.startswith("amt") else val
    font = ImageFont.truetype(FONT, int((y1-y0)*0.75))
    x1 = min(img.width, max(x1, x0+int(d.textlength(val, font=font))+6))
    d.rectangle([x0,y0,x1,y1], fill=img.getpixel((max(0,x0-3), y0)))
    d.text((x0+2,y0+1), val, font=font, fill=(25,25,25))
    mask = Image.new("L", img.size, 0); ImageDraw.Draw(mask).rectangle([x0,y0,x1,y1], fill=255)
    return out, mask

def coeffs(src, dst):
    A, B = [], []
    for (x,y),(u,v) in zip(src, dst):
        A += [[u,v,1,0,0,0,-x*u,-x*v], [0,0,0,u,v,1,-y*u,-y*v]]; B += [x,y]
    return np.linalg.solve(np.array(A,float), np.array(B,float))

def recapture(img):
    """仅为翻拍的合成近似，正式测试必须补充真机翻拍"""
    a = np.array(img, float); yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]]
    a *= (1 + 0.07*np.sin(xx*1.9 + yy*0.35) + 0.05*np.sin(yy*2.3))[..., None]
    return Image.fromarray(np.clip(a,0,255).astype("uint8")).filter(ImageFilter.GaussianBlur(0.7))

def capture(img, mask, mode, rng):
    if mode == "tilt":
        w,h = img.size; p = int(w*0.16)
        size = (w+2*p, h+2*p); src = [(0,0),(w,0),(w,h),(0,h)]
        j = lambda: rng.randint(-p//2, p//2)
        dst = [(x+p+j(), y+p+j()) for x,y in src]; k = coeffs(src, dst)
        bg = np.random.default_rng(rng.randrange(10**6)).normal((125,95,65), 18, (size[1],size[0],3))
        bg = Image.fromarray(np.clip(bg,0,255).astype("uint8"))
        warp = lambda im, r: im.transform(size, Image.PERSPECTIVE, k, r)
        sh = warp(Image.new("L",img.size,110), Image.NEAREST).filter(ImageFilter.GaussianBlur(14))
        bg.paste(Image.new("RGB",size,(30,22,16)), (14,18), sh)
        bg.paste(warp(img, Image.BICUBIC), (0,0), warp(Image.new("L",img.size,255), Image.NEAREST))
        return bg, warp(mask, Image.NEAREST)
    if mode == "lowlight":
        img = ImageEnhance.Brightness(img).enhance(0.6)
        glare = Image.new("L", img.size, 0); w,h = img.size
        ImageDraw.Draw(glare).ellipse([w*0.5,h*0.05,w*0.95,h*0.4], fill=110)
        img = Image.composite(Image.new("RGB",img.size,"white"), img, glare.filter(ImageFilter.GaussianBlur(60)))
    return img, mask

def post(img, mask, mode, path):
    if mode == "recompress":
        size = (int(img.width*0.7), int(img.height*0.7))
        img, mask = img.resize(size, Image.LANCZOS), mask.resize(size, Image.NEAREST)
        path = path.with_suffix(".jpg"); img.save(path, quality=60)
    elif mode == "screenshot":
        bar = 70; canvas_ = Image.new("RGB", (img.width, img.height+2*bar), "black")
        canvas_.paste(img, (0,bar)); m = Image.new("L", canvas_.size, 0); m.paste(mask,(0,bar))
        ImageDraw.Draw(canvas_).text((20,20), "09:41", font=ImageFont.truetype(FONT,28), fill="white")
        img, mask = canvas_, m; path = path.with_suffix(".png"); img.save(path)
    else:
        path = path.with_suffix(".png"); img.save(path)
    return path, mask

# L9 正交表（与测试设计文档一致）
PDF_L9 = [("bank","edit","direct","addr"),("bank","overlay","reprint","name"),("bank","rebuild","scan","amt"),
          ("utility","edit","reprint","amt"),("utility","overlay","scan","addr"),("utility","rebuild","direct","name"),
          ("other","edit","scan","name"),("other","overlay","direct","amt"),("other","rebuild","reprint","addr")]
IMG_L9 = [("id","edit","original","flat"),("id","ai","recompress","tilt"),("id","recapture","screenshot","lowlight"),
          ("license","edit","recompress","lowlight"),("license","ai","screenshot","flat"),("license","recapture","original","tilt"),
          ("bill","edit","screenshot","tilt"),("bill","ai","original","lowlight"),("bill","recapture","recompress","flat")]

def build(out, n, seed):
    out = Path(out); man = []
    for d in ("pdf","img","mask","ai_tasks"): (out/d).mkdir(parents=True, exist_ok=True)
    def log(**kw): man.append(kw)
    for region in R:
        for i in range(n):
            for row, (doc, how, save, field) in enumerate(PDF_L9, 1):
                sid = f"{region}_P{row}_{i:02d}"; rng = random.Random(f"{seed}{sid}")
                rec = make_record(rng, region, doc); orig = pdf_bytes(rec)
                new, keys = tamper(rng, rec, field)
                if how == "edit": bad = edit_text(orig, new)
                elif how == "overlay": bad = overlay(orig, rec, new, keys)
                else:
                    new = rebuild(new)
                    bad = pdf_bytes(new, rng.choice(["SpecimenStatementEngine 1.0","GenericPDFLib 2.3"]))
                good = orig
                if save == "direct" and i % 2:       # 良性增量更新，避免“增量=造假”
                    w = PdfWriter(io.BytesIO(orig), incremental=True)
                    w.add_metadata({"/Keywords": "archived"}); good = write(w)
                for label, data in (("genuine",good), ("forged",bad)):
                    p = out/"pdf"/f"{sid}_{label}.pdf"; p.write_bytes(save_as(data, save))
                    log(file=str(p.relative_to(out)), group=sid, label=label, region=region, doc=doc,
                        template=f"{doc}-{rec['style']}", forgery=how if label=="forged" else None, save=save,
                        field=field if label=="forged" else None,
                        bbox_pt=boxes(new, keys) if label=="forged" else [], truth=new if label=="forged" else rec)
            for row, (doc, how, pp, cap) in enumerate(IMG_L9, 1):
                sid = f"{region}_I{row}_{i:02d}"; rng = random.Random(f"{seed}{sid}")
                key = rng.choice(["name","addr"])
                if doc == "bill":
                    rec = make_record(rng, region, "utility"); base = paper(render(pdf_bytes(rec)), sid)
                    box = tuple(int(v*SCALE) for v in boxes(rec,[key])[0])
                else:
                    base, rec, bx = id_card(rng, region); box = bx[key]
                    if doc == "license": ImageDraw.Draw(base).rectangle([0,590,1000,630], fill=(150,100,60))
                new, _ = tamper(rng, rec, key)
                empty = Image.new("L", base.size, 0)
                def emit(img, mask, label):
                    cr = random.Random(f"{seed}{sid}cap")      # 真伪件使用相同拍摄参数
                    img2, m2 = capture(img, mask, cap, cr)
                    p, m2 = post(img2, m2, pp, out/"img"/f"{sid}_{label}")
                    mp = None
                    if m2.getbbox(): mp = out/"mask"/f"{sid}.png"; m2.save(mp)
                    log(file=str(p.relative_to(out)), group=sid, label=label, region=region, doc=doc,
                        forgery=how if label=="forged" else None, post=pp, capture=cap,
                        mask=str(mp.relative_to(out)) if mp else None)
                emit(base, empty, "genuine")
                if how == "edit": bad, mask = img_edit(rng, base, rec, new, key, box); emit(bad, mask, "forged")
                elif how == "recapture":
                    bad, mask = img_edit(rng, base, rec, new, key, box); emit(recapture(bad), mask, "forged")
                else:   # AI 重绘：导出任务，由外部图像模型完成
                    _, mask = img_edit(rng, base, rec, new, key, box)
                    base.save(out/"ai_tasks"/f"{sid}_input.png"); mask.save(out/"ai_tasks"/f"{sid}_mask.png")
                    (out/"ai_tasks"/f"{sid}.json").write_text(json.dumps(dict(sid=sid, region=region, doc=doc,
                        post=pp, capture=cap, seed=seed,
                        prompt=f"This is a fictional SPECIMEN test document. Replace only the text inside the masked area with: {new[key]}. Keep font, color and background. Keep the SPECIMEN marking."),
                        ensure_ascii=False), encoding="utf-8")
    (out/"manifest.jsonl").write_text("".join(json.dumps(m, ensure_ascii=False)+"\n" for m in man), encoding="utf-8")
    print(f"{len(man)} files; AI tasks pending: {len(list((out/'ai_tasks').glob('*.json')))}")

def apply_ai(out):
    """把模型结果放为 ai_tasks/<sid>_result.png 后运行；只回贴遮罩区域，保证标注准确"""
    out = Path(out); done = 0
    seen = {json.loads(l)["file"] for l in (out/"manifest.jsonl").read_text(encoding="utf-8").splitlines()}
    for task in (out/"ai_tasks").glob("*.json"):
        t = json.loads(task.read_text(encoding="utf-8")); sid = t["sid"]
        res = out/"ai_tasks"/f"{sid}_result.png"
        if not res.exists(): continue
        base = Image.open(out/"ai_tasks"/f"{sid}_input.png").convert("RGB")
        mask = Image.open(out/"ai_tasks"/f"{sid}_mask.png").convert("L")
        gen = Image.open(res).convert("RGB").resize(base.size, Image.LANCZOS)
        img, m = capture(Image.composite(gen, base, mask), mask, t["capture"], random.Random(f"{t['seed']}{sid}cap"))
        p, m = post(img, m, t["post"], out/"img"/f"{sid}_forged")
        rel = str(p.relative_to(out))
        if rel in seen: continue
        m.save(out/"mask"/f"{sid}.png")
        with open(out/"manifest.jsonl","a",encoding="utf-8") as f:
            f.write(json.dumps(dict(file=rel, group=sid, label="forged", region=t["region"], doc=t["doc"],
                forgery="ai", post=t["post"], capture=t["capture"], mask=f"mask/{sid}.png"), ensure_ascii=False)+"\n")
        done += 1
    print("added", done)

if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("cmd", choices=["all","apply-ai"])
    a.add_argument("--out", default="dataset"); a.add_argument("--n", type=int, default=1)
    a.add_argument("--seed", type=int, default=42); x = a.parse_args()
    build(x.out, x.n, x.seed) if x.cmd == "all" else apply_ai(x.out)
