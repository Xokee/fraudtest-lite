#!/usr/bin/env python3
"""虚构国家证件生成器：护照(TD3)、身份证(TD1,正反面)、驾照(二维码)。
用法: python gen_id.py --out id_dataset --n 3   （需与 gen.py 同目录）"""
import argparse, io, json, random, datetime as dt
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from reportlab.pdfgen import canvas
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.graphics import renderPDF
import gen

F = lambda s: ImageFont.truetype(gen.FONT, s)
MONO = next((p for p in ["/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf","C:/Windows/Fonts/consola.ttf",
                         "/System/Library/Fonts/Menlo.ttc"] if Path(p).exists()), gen.FONT)
# 虚构国家（MRZ 代码 UTO 为样张惯用的虚构国代码）
STYLES = [("乌托邦共和国 REPUBLIC OF UTOPIA",(34,68,120),(228,236,246)),
          ("样本联邦 SAMPLE FEDERATION",(120,40,60),(247,234,232)),
          ("测试群岛 TEST ISLANDS",(20,100,90),(228,243,238)),
          ("虚构公国 PRINCIPALITY OF SPECIMEN",(90,70,130),(238,233,246))]
NAMES = [("SPECIMEN","ALEX","样本 艾力"),("TESTER","MEI LING","测试 美玲"),("SAMPLE","WEI JIE","范例 伟杰"),
         ("DEMO","NUR AINA","示例 艾娜"),("MOCK","RAVI","虚构 拉维"),("EXAMPLE","KA YAN","例子 嘉欣")]

def check(s):
    val = lambda c: int(c) if c.isdigit() else 0 if c == "<" else ord(c)-55
    return str(sum(val(c)*(7,3,1)[i%3] for i,c in enumerate(s)) % 10)

def mrz(r, kind):
    pad = lambda s,n: s.replace(" ","<")[:n].ljust(n,"<")
    name = f'{r["surname"]}<<{r["given"]}'
    ymd = lambda d: d[2:].replace("-","")
    no, b, e = pad(r["number"],9), ymd(r["birth"]), ymd(r["expiry"])
    if kind == "passport":
        opt = "<"*14
        comp = no+check(no)+b+check(b)+e+check(e)+opt+"<"
        return [pad("P<UTO"+name.replace(" ","<"),44),
                no+check(no)+"UTO"+b+check(b)+r["sex"]+e+check(e)+opt+"<"+check(comp)]
    l1 = "IDUTO"+no+check(no)+"<"*15
    l2 = b+check(b)+r["sex"]+e+check(e)+"UTO"+"<"*11
    l2 += check(l1[5:30]+l2[:7]+l2[8:15]+l2[18:29])
    return [l1, l2, pad(name,30)]

def record(rng):
    idx = rng.randrange(len(NAMES)); s,g,local = NAMES[idx]
    birth = dt.date(rng.randint(1960,2004), rng.randint(1,12), rng.randint(1,28))
    issue = dt.date(rng.randint(2019,2025), rng.randint(1,12), rng.randint(1,28))
    return dict(surname=s, given=g, local=local, sex="MFMFMF"[idx], birth=str(birth), issue=str(issue),
                expiry=str(issue.replace(year=issue.year+10)), number=f"T{rng.randint(10**7,10**8-1)}",
                address=f"{rng.randint(1,300)} Specimen Road, Unit {rng.randint(1,40)}, Testville",
                face=rng.randrange(10**6), style=rng.randrange(len(STYLES)))

def avatar(seed, w, h):
    r = random.Random(seed); im = Image.new("RGB",(300,380),(r.randint(190,225),)*3); d = ImageDraw.Draw(im)
    skin = r.choice([(232,190,160),(205,158,120),(160,115,85),(240,208,180)]); hair = r.choice([(30,25,22),(80,52,35),(120,110,100)])
    d.ellipse([20,270,280,520], fill=tuple(r.randint(30,150) for _ in range(3)))
    d.rectangle([125,220,175,290], fill=skin); fw = r.randint(70,92)
    d.ellipse([150-fw-10,45,150+fw+10,r.randint(180,270)], fill=hair); d.ellipse([150-fw,70,150+fw,255], fill=skin)
    ey = r.randint(145,162)
    for x in (115,185): d.ellipse([x-9,ey-5,x+9,ey+5], fill=(40,30,28)); d.line([x-16,ey-18,x+16,ey-20], fill=hair, width=5)
    d.line([150,ey+8,144,ey+40,155,ey+42], fill=(120,80,60), width=3); d.arc([122,195,178,228], 20,160, fill=(140,60,60), width=4)
    return im.resize((w,h), Image.LANCZOS).filter(ImageFilter.GaussianBlur(0.6))

def qr(text, size):
    b = io.BytesIO(); c = canvas.Canvas(b, pagesize=(size,size))
    q = QrCodeWidget(text); x0,y0,x1,y1 = q.getBounds()
    d = Drawing(size,size,transform=[size/(x1-x0),0,0,size/(y1-y0),0,0]); d.add(q); renderPDF.draw(d,c,0,0); c.save()
    return gen.pdfium.PdfDocument(b.getvalue())[0].render(scale=1).to_pil().convert("RGB")

def background(w, h, main, light, seed):
    im = Image.new("RGB",(w,h),light); d = ImageDraw.Draw(im); r = random.Random(seed)
    tint = tuple(int(l*0.85+m*0.15) for l,m in zip(light,main))
    for k in range(-5, h//16+5):      # 装饰曲线，不模仿任何防伪纹样
        d.line([(x, k*16+22*np.sin(x/r.uniform(55,60)+k*0.5)) for x in range(0,w+1,6)], fill=tint, width=1)
    return im

def draw(r, kind, viz_mrz=None):
    """返回 (图像, 字段框)。viz_mrz: 生成 MRZ 所用记录，默认与版面一致"""
    title, main, light = STYLES[r["style"]]; src = viz_mrz or r
    w,h = (1200,840) if kind=="passport" else (1010,640); bx = {}
    im = background(w,h,main,light,r["style"]); d = ImageDraw.Draw(im)
    label = {"passport":"护照 PASSPORT","id":"身份证 IDENTITY CARD","license":"驾驶执照 DRIVING LICENCE"}[kind]
    d.rectangle([0,0,w,92], fill=main); d.text((30,12), title, font=F(30), fill="white"); d.text((30,54), label, font=F(24), fill="white")
    pw,ph = (260,330) if kind=="passport" else (220,280)
    im.paste(avatar(r["face"],pw,ph),(40,130)); bx["photo"] = [40,130,40+pw,130+ph]
    im.paste(avatar(r["face"],pw//3,ph//3).convert("L").convert("RGB"), (w-pw//3-40,120))
    x = 40+pw+40
    def field(key, lab, val, y, col=0):
        xx = x+col*290
        d.text((xx,y), lab, font=F(17), fill=main); d.text((xx,y+22), val, font=F(27), fill=(20,20,25))
        bx[key] = [xx, y+22, xx+int(d.textlength(val,font=F(27)))+8, y+56]
    field("number","证件号 No.",r["number"],115)
    field("surname","姓 Surname",r["surname"],182); field("local","中文姓名",r["local"],182,1)
    field("given","名 Given names",r["given"],249); field("sex","性别 Sex",r["sex"],249,1)
    field("birth","出生日期 Date of birth",r["birth"],316)
    field("issue","签发日期 Issue",r["issue"],383); field("expiry","有效期至 Expiry",r["expiry"],383,1)
    if kind != "passport": field("address","地址 Address",r["address"],450) if kind=="license" else None
    d.text((40,480 if kind=="passport" else 430), "SPECIMEN 虚构样本", font=F(26), fill=(190,40,40))
    if kind == "passport":
        d.rectangle([0,h-150,w,h], fill=(250,250,248))
        for i,line in enumerate(mrz(src,kind)): d.text((45,h-128+i*55), line, font=ImageFont.truetype(MONO,42), fill=(15,15,15))
        bx["mrz"] = [40,h-132,w-40,h-25]
    elif kind == "license":
        d.text((40,500), "准驾类别 Class: TEST-B", font=F(22), fill=main)
        im.paste(qr(json.dumps({k:src[k] for k in ("number","surname","birth","expiry")}), 130), (w-165,h-160))
        bx["qr"] = [w-165,h-160,w-35,h-30]
    return im, bx

def back(r, src=None):
    title, main, light = STYLES[r["style"]]; im = background(1010,640,main,light,r["style"]+9); d = ImageDraw.Draw(im)
    d.text((40,40), "地址 Address", font=F(20), fill=main); d.text((40,70), r["address"], font=F(28), fill=(20,20,25))
    d.text((40,160), "SPECIMEN 虚构样本 · NOT A REAL DOCUMENT", font=F(24), fill=(190,40,40))
    d.rectangle([0,400,1010,640], fill=(250,250,248))
    for i,line in enumerate(mrz(src or r,"id")): d.text((45,430+i*62), line, font=ImageFont.truetype(MONO,48), fill=(15,15,15))
    return im

# 伪造手法: 名称 -> 预期能抓到它的检查
FORGERY = {"viz_only":"MRZ/二维码与版面比对", "mrz_checkdigit":"MRZ 校验位", "expiry_extend":"MRZ/二维码比对",
           "photo_swap":"图像取证(主照片与副照片不一致)", "consistent":"仅凭规则无法发现"}

def make(rng, kind, how):
    r = record(rng); good, bx = draw(r, kind); new = dict(r); keys = []
    if how == "viz_only":
        new["surname"] = rng.choice([n[0] for n in NAMES if n[0]!=r["surname"]]); keys=["surname"]
    elif how == "expiry_extend":
        new["expiry"] = str(int(r["expiry"][:4])+5)+r["expiry"][4:]; keys=["expiry"]
    elif how == "consistent":
        new["number"] = f"T{rng.randint(10**7,10**8-1)}"; keys=["number"]
    bad = good.copy(); mask = Image.new("L", good.size, 0)
    if how == "consistent":
        bad, nbx = draw(new, kind); keys = [k for k in ("number","mrz","qr") if k in nbx]
        for k in keys: ImageDraw.Draw(mask).rectangle(nbx[k], fill=255)
    elif how in ("viz_only","expiry_extend"):
        x0,y0,x1,y1 = bx[keys[0]]; d = ImageDraw.Draw(bad)
        x1 = max(x1, x0+int(d.textlength(new[keys[0]],font=F(27)))+8)
        d.rectangle([x0,y0,x1,y1], fill=good.getpixel((x0-6,y0+4))); d.text((x0+1,y0+1), new[keys[0]], font=F(27), fill=(20,20,25))
        ImageDraw.Draw(mask).rectangle([x0,y0,x1,y1], fill=255)
    elif how == "photo_swap":
        x0,y0,x1,y1 = bx["photo"]; bad.paste(avatar(r["face"]+1, x1-x0, y1-y0),(x0,y0))
        ImageDraw.Draw(mask).rectangle(bx["photo"], fill=255)
    elif how == "mrz_checkdigit":
        d = ImageDraw.Draw(bad); f = ImageFont.truetype(MONO,42); line = mrz(r,"passport")[1]
        line = line[:9] + str((int(line[9])+1)%10) + line[10:]
        y = good.height-73; d.rectangle([40,y-2,good.width-40,y+52], fill=(250,250,248)); d.text((45,y), line, font=f, fill=(15,15,15))
        cw = d.textlength("0",font=f); ImageDraw.Draw(mask).rectangle([45+9*cw,y,45+10*cw,y+48], fill=255)
    return r, new, good, bad, mask

def build(out, n, seed):
    out = Path(out); (out/"img").mkdir(parents=True, exist_ok=True); (out/"mask").mkdir(exist_ok=True)
    conds = [("original","flat"),("recompress","tilt"),("screenshot","lowlight")]
    man = []
    for kind in ("passport","id","license"):
        hows = [h for h in FORGERY if not (h=="mrz_checkdigit" and kind!="passport")
                and not (kind=="id" and h=="consistent")]
        for how in hows:
            for i in range(n):
                for j,(pp,cap) in enumerate(conds):
                    sid = f"{kind}_{how}_{i:02d}_{j}"; rng = random.Random(f"{seed}{kind}{how}{i}")
                    r,new,good,bad,mask = make(rng,kind,how)
                    for lab,img,m in (("genuine",good,Image.new("L",good.size,0)),("forged",bad,mask)):
                        im2,m2 = gen.capture(img,m,cap,random.Random(f"{seed}{sid}"))
                        p,m2 = gen.post(im2,m2,pp,out/"img"/f"{sid}_{lab}")
                        mp = None
                        if lab=="forged": mp=f"mask/{sid}.png"; m2.save(out/mp)
                        man.append(dict(file=f"img/{p.name}", group=f"{kind}_{how}_{i:02d}", label=lab, doc=kind,
                            forgery=how if lab=="forged" else None, expected_check=FORGERY[how] if lab=="forged" else None,
                            post=pp, capture=cap, style=r["style"], mask=mp, truth=r if lab=="genuine" else new))
                    if kind=="id":   # 背面(含 MRZ)，与正面同组
                        p,_ = gen.post(back(r),Image.new("L",(1010,640),0),pp,out/"img"/f"{sid}_back")
                        man.append(dict(file=f"img/{p.name}", group=f"{kind}_{how}_{i:02d}", label="genuine", doc="id_back", mrz=mrz(r,"id"), post=pp))
    (out/"manifest.jsonl").write_text("".join(json.dumps(m,ensure_ascii=False)+"\n" for m in man), encoding="utf-8")
    print(len(man), "files")

if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--out",default="id_dataset"); a.add_argument("--n",type=int,default=2)
    a.add_argument("--seed",type=int,default=7); x = a.parse_args(); build(x.out,x.n,x.seed)
