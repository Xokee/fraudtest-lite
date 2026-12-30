#!/usr/bin/env python3
"""地址证明(POA)样本生成器: 12 类 x 4 版式 x 5 地区。全部为虚构机构。需与 gen.py 同目录。
  python poa.py --out poa_dataset --n 1"""
import argparse, io, json, random, datetime as dt
from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from pypdf import PdfReader, PdfWriter
import gen, marks, fields
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.graphics import renderPDF

W, H = gen.W, gen.H
LANG = {"CN":0, "TW":1, "HK":1, "SG":2, "MY":2}
# 类型: (标题 简/繁/英, 样式 bill|statement|letter, 虚构机构名)
DOCS = {
 "electricity":(("电费账单","電費帳單","Electricity Bill"),"bill","BrightGrid Power"),
 "water":(("水费账单","水費帳單","Water Bill"),"bill","ClearStream Water"),
 "gas":(("燃气账单","燃氣帳單","Gas Bill"),"bill","Bluejet Gas"),
 "mobile":(("手机话费账单","行動電話帳單","Mobile Phone Bill"),"bill","Orbit Mobile"),
 "broadband":(("宽带费账单","寬頻費帳單","Broadband Bill"),"bill","FibreNest"),
 "management":(("物业费缴费单","管理費繳費單","Management Fee Notice"),"bill","Greenview Property"),
 "bank":(("银行对账单","銀行對帳單","Bank Statement"),"statement","Aurora Bank"),
 "card":(("信用卡账单","信用卡帳單","Credit Card Statement"),"statement","Kestrel Card"),
 "tax":(("税费通知书","稅款通知書","Tax Assessment Notice"),"letter","Meridian Revenue Office"),
 "insurance":(("保险通知函","保險通知函","Insurance Policy Letter"),"letter","Harbour Mutual"),
 "employer":(("在职及住址证明","在職及住址證明","Employment and Address Letter"),"letter","Northfield Trading Ltd"),
 "tenancy":(("房屋租赁确认书","房屋租賃確認書","Tenancy Confirmation"),"letter","Lakeside Lettings"),
}
T = {k:v for k,v in zip("name addr date ref desc amt total due item body1 body2 sign note".split(), zip(
 ("户名","地址","出单日期","编号","项目","金额","合计","缴费期限","费用项","兹确认下列人士的现居住地址如下。","本函仅供软件测试使用。","授权签署（虚构）","虚构测试样本"),
 ("戶名","地址","製單日期","編號","項目","金額","合計","繳費期限","費用項","茲確認下列人士的現居住地址如下。","本函僅供軟件測試使用。","授權簽署（虛構）","虛構測試樣本"),
 ("Name","Address","Issue date","Reference","Description","Amount","Total","Due date","Charge","We confirm the current residential address of the person below.","This letter is for software testing only.","Authorised signatory (fictional)","Fictional test specimen")))}
PAL = [((16,60,110),(233,240,248)), ((0,105,92),(232,244,241)), ((120,35,60),(248,237,240)),
       ((70,60,130),(239,236,248)), ((55,60,68),(240,240,237))]

def record(rng, region, doc):
    r = gen.make_record(rng, region, "utility")
    d = dt.date.fromisoformat(r["date"])
    items = [round(rng.uniform(20,900),2) for _ in range(rng.randint(3,6))]
    name = rng.choice(fields.DATA[region]["names"])
    return dict(region=region, doc=doc, email=fields.email(name,rng), phone=fields.phone(rng,region), name=name, addr=fields.address(rng,region), date=str(d), due=str(d+dt.timedelta(21)),
                ref=r["acct"], items=items, total=round(sum(items),2), cur=r["total"] and gen.R[region]["cur"])

def rgb(c): return [v/255 for v in c]

MARKS = ["watermark","seal"]

def icon(c, doc, x, y, col):
    """原创简笔图标"""
    c.saveState(); c.setFillColorRGB(1,1,1); c.circle(x,y,21,stroke=0,fill=1)
    c.setFillColorRGB(*rgb(col)); c.setStrokeColorRGB(*rgb(col)); c.setLineWidth(2.5)
    def poly(*pts):
        p=c.beginPath(); p.moveTo(x+pts[0][0],y+pts[0][1])
        for a,b in pts[1:]: p.lineTo(x+a,y+b)
        p.close(); c.drawPath(p,stroke=0,fill=1)
    if doc=="electricity": poly((3,15),(-9,-2),(-1,-2),(-4,-15),(9,3),(1,3))
    elif doc=="water": c.circle(x,y-4,9,stroke=0,fill=1); poly((0,15),(-8,0),(8,0))
    elif doc=="gas": poly((0,15),(-10,-4),(-5,-13),(5,-13),(10,-3),(4,2),(3,-5))
    elif doc=="mobile": c.roundRect(x-7,y-13,14,26,3); c.circle(x,y-8,1.5,fill=1)
    elif doc=="broadband":
        for r in (5,10,15): c.arc(x-r,y-8-r,x+r,y-8+r,45,90)
        c.circle(x,y-8,2,fill=1)
    elif doc in ("bank","card","tax"):
        poly((0,14),(-13,5),(13,5))
        for dx in (-9,-2,5): c.rect(x+dx,y-9,4,12,stroke=0,fill=1)
        c.rect(x-13,y-13,26,3,stroke=0,fill=1)
    else: poly((0,13),(-13,1),(13,1)); c.rect(x-9,y-12,18,13,stroke=0,fill=1)
    c.restoreState()

def extras(c, rec, kind, main, light, left):
    """账单/对账单下半页：柱状图、占比环图、二维码、提示横幅"""
    if kind == "letter": return
    v = rec["items"]; top = max(v); base = H-640
    c.saveState(); c.setFillColorRGB(*rgb(main)); c.setFont("CJK",9)
    c.drawString(left, H-508, {0:"趋势图",1:"趨勢圖",2:"Trend"}[LANG[rec["region"]]])
    for i,a in enumerate(v):
        c.setFillColorRGB(*rgb(main)); c.roundRect(left+i*34, base, 22, 100*a/top, 3, stroke=0, fill=1)
    start = 90; cx, cy, r = 430, H-572, 55
    for i,a in enumerate(v):
        ext = 360*a/sum(v); f = .25+.75*(i+1)/len(v)
        c.setFillColorRGB(*[1-f*(1-q/255) for q in main]); c.wedge(cx-r,cy-r,cx+r,cy+r,start,ext,stroke=0,fill=1); start += ext
    c.setFillColorRGB(1,1,1); c.circle(cx,cy,28,stroke=0,fill=1)
    q = QrCodeWidget("SPECIMEN-TEST "+rec["ref"]); x0,y0,x1,y1 = q.getBounds()
    d = Drawing(56,56,transform=[56/(x1-x0),0,0,56/(y1-y0),0,0]); d.add(q); renderPDF.draw(d,c,350,H-794)
    c.setFillColorRGB(*rgb(light)); c.roundRect(left-8,H-700,W-left-32,40,8,stroke=0,fill=1)
    for k in range(5):
        c.setFillColorRGB(*rgb(main)); c.circle(left+10+k*16,H-680,5-k*.7,stroke=0,fill=1)
    c.setFont("CJK",10); c.drawString(left+100,H-684,{0:"节约用能，从日常开始（虚构宣传语）",1:"節約能源，從日常開始（虛構宣傳語）",2:"Go paperless - fictional promo message"}[LANG[rec["region"]]])
    c.restoreState()

def fit(s, size, layout):
    room = 232 if layout == 1 else 296
    return min(size, size*room/pdfmetrics.stringWidth(s,"CJK",size))

NOTICE = [("虚构测试样本，不具任何效力","虛構測試樣本，不具任何效力","Fictional specimen. Not valid for any purpose."),
          ("本文件内容为虚构，仅供系统测试","本文件內容為虛構，僅供系統測試","Sample data for software testing only"),
          ("测试用样张 · 机构与人物均不存在","測試用樣張 · 機構與人物均不存在","Specimen - issuer and holder do not exist"),
          ("示范文件，请勿作为任何证明使用","示範文件，請勿作為任何證明使用","Demonstration copy - not proof of anything"),
          ("演示数据（虚构）","演示資料（虛構）","DEMO DATA (fictitious)")]
WM = ["watermark","tiled","ring",None,"tiled"]   # None: 只用页面内的文字声明

def notice(c, st, li, main, light):
    s = NOTICE[st][li]; w = pdfmetrics.stringWidth(s,"CJK",8)
    c.saveState(); c.setFont("CJK",8)
    if st == 0:
        c.setFillColorRGB(*rgb((190,30,30))); c.rect(0,0,W,20,stroke=0,fill=1); c.setFillColorRGB(1,1,1); c.drawCentredString(W/2,7,s)
    elif st == 1:
        c.setStrokeColorRGB(*rgb(main)); c.line(40,26,W-40,26); c.setFillColorRGB(.3,.3,.3); c.drawCentredString(W/2,13,s)
    elif st == 2:
        c.setStrokeColorRGB(*rgb((180,40,40))); c.setFillColorRGB(*rgb((180,40,40))); c.roundRect((W-w)/2-8,9,w+16,17,8); c.drawCentredString(W/2,14.5,s)
    elif st == 3:
        c.translate(W-9,H*.3); c.rotate(90); c.setFillColorRGB(*rgb(main)); c.drawString(0,0,s+"   "+s)
    else:
        c.setFillColorRGB(*rgb(light)); c.rect(0,0,W,30,stroke=0,fill=1); c.setFillColorRGB(*rgb(main)); c.drawString(40,12,s)
        c.drawRightString(W-40,12,"SPECIMEN")
    c.restoreState()

def page_marks(st): return ([WM[st]] if WM[st] else []) + [m for m in MARKS if m != "watermark"]

def draw(rec, layout, producer="SpecimenEngine 1.0"):
    title, kind, issuer = DOCS[rec["doc"]]; li = LANG[rec["region"]]; t = lambda k: T[k][li]
    main, light = PAL[(layout + list(DOCS).index(rec["doc"])) % len(PAL)]
    buf = io.BytesIO(); c = canvas.Canvas(buf, pagesize=(W,H)); c.setProducer(producer); boxes = {}
    def box(x,y,w,h,col): c.setFillColorRGB(*rgb(col)); c.rect(x,H-y-h,w,h,stroke=0,fill=1)
    def text(x,y,s,size=10,key=None,col=(25,25,30),bg=(255,255,255)):
        if key == "addr": size = fit(s, size, layout)
        c.setFillColorRGB(*rgb(col)); c.setFont("CJK",size); c.drawString(x,H-y,s)
        if key: boxes[key] = (x,y,size,bg,col,pdfmetrics.stringWidth(s,"CJK",size))
    white = (255,255,255); head = f'{gen.R[rec["region"]]["org"]} {issuer}'
    # 四种页眉版式
    if layout == 0:
        box(0,0,W,92,main); text(40,44,head,18,col=white); text(40,70,title[li],12,col=white); left = 40
    elif layout == 1:
        box(0,0,120,H,light); box(0,0,120,8,main); text(12,44,issuer,9,col=main); left = 145
        text(left,50,head,17,col=main); text(left,76,title[li],13)
    elif layout == 2:
        text(40,48,head,19,col=main); box(40,62,515,3,main); text(40,88,title[li],14); left = 40
    else:
        box(W-210,24,180,66,main); text(W-200,52,title[li] if li < 2 else title[2][:24],10,col=white)
        text(40,48,head,16,col=main); box(40,100,515,1,main); left = 40
    bg = light if kind != "letter" else white
    if kind != "letter": box(left-8,118,min(310,378-left+8),92,light)
    y = 138
    if kind == "letter":
        text(left,y,t("body1"),10); y += 30
    for k in ("name","addr"):
        text(left,y,t(k),8,col=main,bg=bg); text(left,y+17,rec[k],10,k,bg=bg); y += 42
    text(left, y+2, f'{rec["email"]}   {rec["phone"]}', 8, col=(90,90,95), bg=bg)
    if kind == "letter": y += 20
    mx = 385 if kind != "letter" else left
    my = 138 if kind != "letter" else y+10
    for i,k in enumerate(("date","ref")):
        text(mx,my+i*36,t(k),8,col=main); text(mx,my+i*36+15,rec[k],10,k)
    if kind == "letter":
        text(left,my+100,t("body2"),10); box(left,my+170,150,1,(90,90,90)); text(left,my+186,t("sign"),9)
        c.setStrokeColorRGB(*rgb(main)); c.setLineWidth(2); c.circle(left+240,H-my-160,38); text(left+218,my+164,"TEST",14,col=main)
    else:
        y = 250; box(left-8,y-14,W-left-32,20,main); text(left,y,t("desc"),9,col=white); text(440,y,t("amt"),9,col=white)
        for i,v in enumerate(rec["items"]):
            y += 24; rowbg = light if i%2 else white
            if i%2: box(left-8,y-15,W-left-32,22,light)
            text(left,y,f'{t("item")} {i+1}',9,bg=rowbg); text(440,y,f"{v:,.2f}",9,f"item{i}",bg=rowbg)
        y += 40; box(330,y-18,225,30,light); text(340,y+2,t("total"),10,bg=light)
        text(440,y+2,f'{rec["cur"]} {rec["total"]:,.2f}',11,"total",bg=light)
        if kind == "bill":
            text(left,y+44,f'{t("due")}: {rec["due"]}',10)
            box(left-8,720,W-left-32,1,(150,150,150)); text(left,742,f'{rec["ref"]}   {rec["cur"]} {rec["total"]:,.2f}',10)
            x = left
            for ch in rec["ref"]*2:
                c.setFillColorRGB(0,0,0); c.rect(x,H-790,1+ord(ch)%3,28,stroke=0,fill=1); x += 6
    icon(c, rec["doc"], W-58, H-166 if layout==3 else H-36 if layout==2 else H-46, main)
    extras(c, rec, kind, main, light, left)
    st = rec.get("style",0); marks.paint(c, W, H, page_marks(st)); notice(c, st, li, main, light)
    c.save(); return buf.getvalue(), boxes

def patch(orig, rec, boxes, key, value):
    """增量保存的局部改字；水印在遮盖块内重绘，避免露出缺口"""
    x,y,size,bg,col,old_w = boxes[key]
    if key == "addr": size = min(size, size*old_w/pdfmetrics.stringWidth(value,"CJK",size))
    w = max(old_w, pdfmetrics.stringWidth(value,"CJK",size))+4
    b = io.BytesIO(); c = canvas.Canvas(b, pagesize=(W,H))
    p = c.beginPath(); p.rect(x-1,H-y-3,w,size+3); c.saveState(); c.clipPath(p,stroke=0,fill=0)
    c.setFillColorRGB(*rgb(bg)); c.rect(x-1,H-y-3,w,size+3,stroke=0,fill=1)
    c.setFillColorRGB(*rgb(col)); c.setFont("CJK",size); c.drawString(x,H-y,value); marks.paint(c,W,H,page_marks(rec.get("style",0))); c.restoreState(); c.save()
    wr = PdfWriter(io.BytesIO(orig), incremental=True)
    wr.pages[0].merge_page(PdfReader(io.BytesIO(b.getvalue())).pages[0])
    out = io.BytesIO(); wr.write(out); return out.getvalue(), [x-1,y-size,x-1+w,y+3]

def change(rng, rec):
    kind = DOCS[rec["doc"]][1]
    field = rng.choice(["name","addr","date"] + (["total"] if kind != "letter" else []))
    new = dict(rec)
    if field == "name": new[field] = rng.choice([n for n in fields.DATA[rec["region"]]["names"] if n != rec["name"]])
    elif field == "addr":
        while new["addr"] == rec["addr"]: new["addr"] = fields.address(rng, rec["region"])
    elif field == "date": new["date"] = str(dt.date.fromisoformat(rec["date"])+dt.timedelta(rng.randint(30,60)))
    else: new["total"] = round(rec["total"]*rng.uniform(1.5,3),2)
    shown = f'{new["cur"]} {new["total"]:,.2f}' if field == "total" else new[field]
    return new, field, shown

def build(out, n, seed):
    out = Path(out); (out/"pdf").mkdir(parents=True, exist_ok=True); (out/"img").mkdir(exist_ok=True); rows = []
    for ri, region in enumerate(gen.R):
        for di, doc in enumerate(DOCS):
            for i in range(n):
                rng = random.Random(f"{seed}{region}{doc}{i}"); layout = (ri+di+i) % 4; sid = f"{region}_{doc}_{i:02d}"
                rec = record(rng, region, doc); rec["style"] = (ri+di*2+i)%5; good, boxes = draw(rec, layout)
                new, field, shown = change(rng, rec); edited, bbox = patch(good, rec, boxes, field, shown)
                other = record(random.Random(f"{seed}{sid}full"), region, doc); other["style"] = rec["style"]; full, _ = draw(other, layout)
                for var, data in (("genuine",good), ("local_edit",edited), ("full_generated",full)):
                    (out/"pdf"/f"{sid}_{var}.pdf").write_bytes(data)
                    gen.render(data).save(out/"img"/f"{sid}_{var}.jpg", quality=88)
                    for fmt in ("pdf","img"):
                        ext = "pdf" if fmt == "pdf" else "jpg"
                        rows.append(dict(file=f"{fmt}/{sid}_{var}.{ext}", group=sid, doc=doc, region=region, template=f"layout{layout}", style=rec["style"],
                            label="genuine" if var=="genuine" else "forged", forgery=None if var=="genuine" else var,
                            field=field if var=="local_edit" else None, bbox_pt=bbox if var=="local_edit" else None))
    (out/"manifest.jsonl").write_text("".join(json.dumps(r,ensure_ascii=False)+"\n" for r in rows), encoding="utf-8")
    print("文件数", len(rows))

if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--out",default="poa_dataset"); a.add_argument("--n",type=int,default=1)
    a.add_argument("--seed",type=int,default=21); a.add_argument("--marks",default="watermark,seal",help="可选 watermark,paid,copy,received,seal,note 或 none")
    x = a.parse_args(); MARKS[:] = [m for m in x.marks.split(",") if m in marks.KINDS]; build(x.out,x.n,x.seed)
