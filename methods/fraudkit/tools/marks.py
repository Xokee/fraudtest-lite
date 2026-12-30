#!/usr/bin/env python3
"""测试印记图层：可给任意 PDF 或图片添加。
  python marks.py 输入目录或文件 --out marked --marks watermark,paid,copy
只做添加；要“去掉”某个印记，请用原文件，或用 poa.py --marks 重新生成。"""
import argparse, io
from pathlib import Path
from reportlab.pdfgen import canvas
from pypdf import PdfReader, PdfWriter
from PIL import Image
import gen

KINDS = ("watermark","tiled","ring","paid","copy","received","seal","note")

def paint(c, W, H, marks):
    def stamp(x, y, text, col, angle):
        c.saveState(); c.translate(x*W, y*H); c.rotate(angle); c.setStrokeColorRGB(*col); c.setFillColorRGB(*col)
        c.setStrokeAlpha(.7); c.setFillAlpha(.7); c.setLineWidth(W*.004); s = W*.032
        w = c.stringWidth(text,"CJK",s)+s; c.roundRect(-w/2,-s*.6,w,s*1.7,s*.25,fill=0); c.setFont("CJK",s)
        c.drawCentredString(0,0,text); c.restoreState()
    for m in marks:
        if m == "watermark":
            c.saveState(); c.setFillColorRGB(.8,.05,.05); c.setFillAlpha(.2); c.setFont("CJK",W*.105)
            for y in (.3,.7):
                c.saveState(); c.translate(W/2,H*y); c.rotate(30); c.drawCentredString(0,0,"SAMPLE 样本"); c.restoreState()
            c.restoreState()
        elif m == "tiled":
            c.saveState(); c.setFillColorRGB(.35,.35,.45); c.setFillAlpha(.11); c.setFont("CJK",W*.024); c.translate(W/2,H/2); c.rotate(-28)
            for j,y in enumerate(range(-int(H*.6),int(H*.6),int(H*.11))):
                for x in range(-int(W*.9),int(W*.9),int(W*.34)): c.drawString(x+(j%2)*W*.17,y,"SPECIMEN 测试样本")
            c.restoreState()
        elif m == "ring":
            c.saveState(); c.setStrokeColorRGB(.2,.3,.6); c.setFillColorRGB(.2,.3,.6); c.setStrokeAlpha(.16); c.setFillAlpha(.18)
            c.setLineWidth(5); c.circle(W*.5,H*.34,W*.2); c.setLineWidth(1.5); c.circle(W*.5,H*.34,W*.17)
            c.setFont("CJK",W*.055); c.drawCentredString(W*.5,H*.33,"SPECIMEN"); c.restoreState()
        elif m == "paid": stamp(.72,.3,"TEST PAID 测试已缴",(.05,.55,.25),12)
        elif m == "copy": stamp(.3,.18,"TEST COPY 测试副本",(.15,.25,.75),-9)
        elif m == "received": stamp(.68,.12,"TEST RECEIVED 测试收件",(.75,.3,.05),6)
        elif m == "note":
            c.saveState(); c.setStrokeColorRGB(.1,.2,.7); c.setFillColorRGB(.1,.2,.7); c.setLineWidth(1.4)
            c.ellipse(W*.54,H*.34,W*.96,H*.4,fill=0); c.setFont("CJK",W*.022); c.drawString(W*.56,H*.41,"test note 测试批注"); c.restoreState()
        elif m == "seal":
            c.saveState(); c.setStrokeColorRGB(.8,.1,.1); c.setFillColorRGB(.8,.1,.1); c.setStrokeAlpha(.65); c.setFillAlpha(.65)
            x,y,r = W*.8,H*.14,W*.075; c.setLineWidth(2.5); c.circle(x,y,r); c.circle(x,y,r*.78)
            c.setFont("CJK",r*.36); c.drawCentredString(x,y+r*.12,"TEST SEAL"); c.drawCentredString(x,y-r*.38,"测试章"); c.restoreState()

def layer(W, H, marks):
    b = io.BytesIO(); c = canvas.Canvas(b, pagesize=(W,H)); paint(c,W,H,marks); c.save(); return b.getvalue()

def apply(path, dest, marks):
    if path.suffix.lower() == ".pdf":
        data = path.read_bytes(); w = PdfWriter(io.BytesIO(data), incremental=True)
        for p in w.pages:
            box = p.mediabox
            p.merge_page(PdfReader(io.BytesIO(layer(float(box.width),float(box.height),marks))).pages[0])
        with open(dest,"wb") as f: w.write(f)
    else:
        im = Image.open(path).convert("RGBA")
        pdf = gen.pdfium.PdfDocument(layer(im.width, im.height, marks))
        top = pdf[0].render(scale=1, fill_color=(0,0,0,0)).to_pil().convert("RGBA").resize(im.size)
        Image.alpha_composite(im, top).convert("RGB").save(dest)

if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("src"); a.add_argument("--out",default="marked")
    a.add_argument("--marks",default="watermark"); x = a.parse_args()
    marks = x.marks.split(","); bad = [m for m in marks if m not in KINDS]
    if bad: raise SystemExit(f"未知印记 {bad}，可选 {KINDS}")
    src, out = Path(x.src), Path(x.out)
    files = [src] if src.is_file() else [p for p in src.rglob("*") if p.suffix.lower() in (".pdf",".jpg",".jpeg",".png",".tif")]
    for p in files:
        dest = out/(p.name if src.is_file() else p.relative_to(src)); dest.parent.mkdir(parents=True, exist_ok=True)
        apply(p, dest, marks)
    print("完成", len(files))
