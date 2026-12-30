#!/usr/bin/env python3
"""虚构国家证件(护照/身份证/驾照)：徽标、签名、副照片、MRZ、拍摄场景。需 gen.py, gen_id.py, fonts/。
  python id_pro.py --out idpro --identities 6 [--faces 合成人脸目录]"""
import argparse, json, math, random
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps
import gen, gen_id, fields

F = lambda s: ImageFont.truetype(gen.FONT, s)
def SG(name, s): 
    p = Path(__file__).parent/"fonts"/name
    return ImageFont.truetype(str(p), s) if p.exists() else F(s)
LANDS = [("UTOPIA","乌托邦共和国",(22,56,104),(222,234,246),(196,156,60),"mountain"),
         ("SAMPLIA","样本联邦",(116,30,58),(246,230,232),(188,148,72),"star"),
         ("TESTLAND","测试群岛",(8,92,82),(222,242,236),(214,132,56),"wave"),
         ("MOCKOVIA","虚构公国",(72,50,120),(236,230,246),(178,150,82),"sun")]
FACES = []
FLAT = []   # 非空时全部输出平面原图(供打印)

def emblem(d, cx, cy, r, col, kind):
    """原创虚构徽标"""
    d.ellipse([cx-r,cy-r,cx+r,cy+r], outline=col, width=max(2,r//12))
    for i in range(24):
        a = i*math.pi/12
        d.ellipse([cx+r*.82*math.cos(a)-2, cy+r*.82*math.sin(a)-2, cx+r*.82*math.cos(a)+2, cy+r*.82*math.sin(a)+2], fill=col)
    s = r*.55
    if kind == "mountain": d.polygon([(cx-s,cy+s*.6),(cx-s*.25,cy-s*.6),(cx+s*.1,cy),(cx+s*.4,cy-s*.3),(cx+s,cy+s*.6)], fill=col)
    elif kind == "wave":
        for k in (-1,0,1): d.line([(cx-s+i*s/10, cy+k*s*.45+s*.18*math.sin(i*.9)) for i in range(21)], fill=col, width=max(3,r//10))
    else:
        n = 5 if kind == "star" else 12
        d.polygon([(cx+(s if i%2==0 else s*.45)*math.cos(i*math.pi/n-math.pi/2), cy+(s if i%2==0 else s*.45)*math.sin(i*math.pi/n-math.pi/2)) for i in range(2*n)], fill=col)

def face(seed, w, h):
    if FACES: return ImageOps.fit(Image.open(FACES[seed % len(FACES)]).convert("RGB"), (w,h))
    return gen_id.avatar(seed, w, h)

def signature(img, r, box, seed):
    x0,y0,x1,y1 = box; d = ImageDraw.Draw(img); rng = random.Random(seed)
    text = f'{r["given"].title()} {r["surname"].title()}'
    size = 54; f = SG(rng.choice(["latin1.ttf","latin2.ttf"]), size)
    while d.textlength(text, font=f) > x1-x0-10: size -= 2; f = f.font_variant(size=size)
    d.text((x0+4,y0), text, font=f, fill=(20,25,80))
    d.line([(x0+10+i*8, y1-8+rng.uniform(-3,3)) for i in range(int((x1-x0)/14))], fill=(20,25,80), width=2)

def draw(r, kind, land, faceseed=None, sigseed=None, ghostseed=None):
    code, cn, main, light, gold, mark = LANDS[land]
    w,h = (1250,880) if kind == "passport" else (1012,638)
    im = gen_id.background(w,h,main,light,land); d = ImageDraw.Draw(im); bx = {}
    for k in range(0, w, 190):    # 装饰性浅色徽记与小字带
        emblem(d, k+95, h//2+40, 70, tuple(int(a*.9+b*.1) for a,b in zip(light,main)), mark)
    d.rectangle([0,0,w,96], fill=main); d.rectangle([0,96,w,102], fill=gold)
    emblem(d, 58, 48, 38, gold, mark)
    title = {"passport":"PASSPORT 护照","id":"IDENTITY CARD 身份证","license":"DRIVING LICENCE 驾驶执照"}[kind]
    d.text((112,12), f"{code} {cn}", font=F(34), fill="white"); d.text((112,58), title, font=F(23), fill=gold)
    d.text((w-24,30), "SPECIMEN", font=F(30), fill=(255,220,220), anchor="ra")
    d.text((10,104), (f"SPECIMEN {code} TEST DOCUMENT · "*12), font=F(10), fill=main)
    pw,ph = (290,370) if kind == "passport" else (230,295)
    fs = r["face"] if faceseed is None else faceseed
    im.paste(face(fs,pw,ph), (38,132)); bx["photo"] = [38,132,38+pw,132+ph]
    d.rectangle([35,129,41+pw,135+ph], outline=gold, width=3)
    ghost = face(fs if ghostseed is None else ghostseed,110,140).convert("L").convert("RGB")
    im.paste(ghost, (w-150,135), Image.new("L",(110,140),120))
    x = pw+75; step = 72 if kind == "passport" else 66
    fields = [("number","证件号 Document No."),("surname","姓 Surname"),("given","名 Given names"),("local","中文姓名"),
              ("birth","出生日期 Date of birth"),("issue","签发日期 Date of issue"),("expiry","有效期至 Date of expiry")]
    for i,(k,lab) in enumerate(fields):
        col, row = (0,i) if i < 4 else (1,i-4)
        xx, y = x+col*330, 130+row*step
        d.text((xx,y), lab, font=F(16), fill=main); d.text((xx,y+20), r[k], font=F(29), fill=(15,18,28))
        bx[k] = [xx, y+20, xx+260, y+56]
    d.text((x+330,130+3*step), "性别 Sex", font=F(16), fill=main); d.text((x+330,150+3*step), r["sex"], font=F(29), fill=(15,18,28))
    sy = 525 if kind == "passport" else 445
    bx["signature"] = [38 if kind != "passport" else x, sy, (38 if kind != "passport" else x)+320, sy+80]
    d.text((bx["signature"][0], sy-18), "持证人签名 Signature", font=F(14), fill=main)
    signature(im, r, bx["signature"], r["face"] if sigseed is None else sigseed)
    d = ImageDraw.Draw(im); emblem(d, w-130, sy+10, 62, (170,40,40), mark)
    d.text((w-130, sy+82), "TEST SEAL", font=F(16), fill=(170,40,40), anchor="mm")
    if kind == "passport":
        d.rectangle([0,h-175,w,h], fill=(250,250,247))
        for i,line in enumerate(gen_id.mrz(r,"passport")): d.text((40,h-150+i*60), line, font=ImageFont.truetype(gen_id.MONO,44), fill=(12,12,12))
    else:
        if kind == "id":        # 通用芯片图案
            d.rounded_rectangle([390,450,480,520], 14, fill=(214,180,90), outline=(130,100,40), width=2)
            for gx in (420,450): d.line([gx,450,gx,520], fill=(130,100,40), width=2)
            d.line([390,485,480,485], fill=(130,100,40), width=2)
        else: im.paste(gen_id.qr(f'SPECIMEN|{r["number"]}|{r["expiry"]}',120), (600,470)); d = ImageDraw.Draw(im)
        d.text((38,h-88), f'地址 {r["address"]}', font=F(22), fill=(15,18,28))
    st = (land + len(kind)) % 4; layer = Image.new("RGBA", im.size); t = ImageDraw.Draw(layer)
    if st == 0: t.text((w/2,h/2), "SPECIMEN 样本", font=F(w//10), fill=(190,20,20,60), anchor="mm"); layer = layer.rotate(22)
    elif st == 1:
        for yy in range(60,h,150):
            for xx in range(-100,w,330): t.text((xx+(yy//150%2)*160,yy), "SPECIMEN", font=F(28), fill=(70,70,100,38))
        layer = layer.rotate(18)
    elif st == 2:
        t.ellipse([w/2-150,h/2-150,w/2+150,h/2+150], outline=(40,60,140,45), width=8); t.text((w/2,h/2),"SPECIMEN",font=F(46),fill=(40,60,140,55),anchor="mm")
    im = Image.alpha_composite(im.convert("RGBA"), layer).convert("RGB"); d = ImageDraw.Draw(im)
    foot = ["FICTIONAL TEST SAMPLE · NOT A REAL DOCUMENT","虚构测试样本 · 不具任何效力","SPECIMEN — ISSUING STATE DOES NOT EXIST","DEMONSTRATION CARD 演示样卡（虚构）"][st]
    if kind == "passport": d.text((w-30,h-192), foot, font=F(15), fill=(150,30,30), anchor="rs")
    elif st % 2: d.text((w-24,h-20), foot, font=F(14), fill=(150,30,30), anchor="rs")
    else: d.rectangle([0,h-24,w,h], fill=main); d.text((w/2,h-12), foot, font=F(14), fill="white", anchor="mm")
    return im, bx

def rounded(im):
    m = Image.new("L", im.size, 0); ImageDraw.Draw(m).rounded_rectangle([0,0,im.width-1,im.height-1], 28, fill=255)
    out = Image.new("RGB", im.size, (60,60,60)); out.paste(im, (0,0), m); return out

def build(out, n, seed):
    out = Path(out); (out/"img").mkdir(parents=True, exist_ok=True); (out/"mask").mkdir(exist_ok=True); rows=[]
    scenes = [("original","flat")] if FLAT else [("original","flat"),("recompress","tilt"),("original","lowlight")]
    for i in range(n):
        for j,kind in enumerate(("passport","id","license")):
            sid = f"{kind}_{i:02d}"; rng = random.Random(f"{seed}{sid}"); r = gen_id.record(rng); r["address"] = fields.address(rng, list(fields.DATA)[i%5]); land = (i+j)%4
            good, bx = draw(r, kind, land); pp, cap = scenes[(i+j)%len(scenes)]
            def patch(key, value):
                im = good.copy(); d = ImageDraw.Draw(im); b = bx[key]
                d.rectangle(b, fill=good.getpixel((b[0]-5,b[1]+6))); d.text((b[0]+1,b[1]+1), value, font=F(28), fill=(8,8,8)); return im
            other = rng.choice([v[0] for v in gen_id.NAMES if v[0] != r["surname"]])
            r2 = dict(gen_id.record(random.Random(f"{seed}{sid}full")), address=fields.address(rng, list(fields.DATA)[i%5]))
            variants = [("genuine", good, None), ("local_edit", patch("surname", other), bx["surname"]),
                        ("photo_swap", draw(r,kind,land,faceseed=r["face"]+1,ghostseed=r["face"])[0], bx["photo"]),
                        ("signature_swap", draw(r,kind,land,sigseed=r["face"]+7)[0], bx["signature"]),
                        ("full_generated", draw(r2,kind,land)[0], None)]
            for var, img, box in variants:
                mask = Image.new("L", good.size, 0)
                if box: ImageDraw.Draw(mask).rectangle(box, fill=255)
                im2, m2 = gen.capture(rounded(img), mask, cap, random.Random(f"{seed}{sid}c"))
                p, m2 = gen.post(im2, m2, pp, out/"img"/f"{sid}_{var}")
                mp = None
                if box: mp = f"mask/{sid}_{var}.png"; m2.save(out/mp)
                rows.append(dict(file=f"img/{p.name}", group=sid, doc="pro_"+kind, label="genuine" if var=="genuine" else "forged",
                    forgery=None if var=="genuine" else var, post=pp, capture=cap, mask=mp, expected_check=None))
    (out/"manifest.jsonl").write_text("".join(json.dumps(x,ensure_ascii=False)+"\n" for x in rows), encoding="utf-8")
    print("图片", len(rows))

if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--out",default="idpro"); a.add_argument("--identities",type=int,default=6)
    a.add_argument("--seed",type=int,default=31); a.add_argument("--faces"); a.add_argument("--flat",action="store_true"); x = a.parse_args()
    if x.faces: FACES[:] = sorted(p for p in Path(x.faces).rglob("*") if p.suffix.lower() in (".jpg",".png",".jpeg"))
    if x.flat: FLAT.append(1)
    build(x.out, x.identities, x.seed)
