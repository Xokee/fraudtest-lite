#!/usr/bin/env python3
"""打印-实拍流程(仅用于本项目的虚构样本)。
  python id_pro.py --flat --out flat
  python print_capture.py sheet flat          # 生成 print_sheet.pdf 和 print_list.csv
  打印(100% 比例)、裁切、手机拍摄，照片命名为 编号.jpg 或 编号_说明.jpg，放进 photos/
  python print_capture.py ingest flat photos  # 生成 captured/manifest.jsonl"""
import csv, json, shutil, sys
from pathlib import Path
from PIL import Image
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader

def sheet(src):
    rows = [json.loads(l) for l in (Path(src)/"manifest.jsonl").read_text(encoding="utf-8").splitlines()]
    mm = 72/25.4; c = canvas.Canvas("print_sheet.pdf", pagesize=(210*mm, 297*mm)); y = 287*mm; col = 0
    with open("print_list.csv","w",newline="",encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["no","file"])
        for i,r in enumerate(rows):
            no = f"{i:03d}"; im = Image.open(Path(src)/r["file"])
            width = (125 if "passport" in r["doc"] else 85.6)*mm; height = width*im.height/im.width
            x = 8*mm
            if y-height-6*mm < 8*mm: c.showPage(); y = 287*mm
            c.drawImage(ImageReader(str(Path(src)/r["file"])), x, y-height, width, height)
            c.setFont("Helvetica",9); c.drawString(x+width+4*mm, y-10, no)   # 编号印在卡外，裁掉
            y -= height+7*mm; w.writerow([no, r["file"]])
    c.save(); print("print_sheet.pdf / print_list.csv", len(rows))

def ingest(src, photos):
    rows = {r["file"]: r for r in (json.loads(l) for l in (Path(src)/"manifest.jsonl").read_text(encoding="utf-8").splitlines())}
    ids = {d["no"]: d["file"] for d in csv.DictReader(open("print_list.csv", encoding="utf-8"))}
    out = Path("captured"); (out/"img").mkdir(parents=True, exist_ok=True); res = []
    for p in sorted(Path(photos).iterdir()):
        no = p.stem.split("_")[0]
        if no not in ids or p.suffix.lower() not in (".jpg",".jpeg",".png"): print("跳过", p.name); continue
        r = rows[ids[no]]; shutil.copy(p, out/"img"/p.name)
        res.append(dict(r, file=f"img/{p.name}", mask=None, capture="real_phone", post="original"))
    (out/"manifest.jsonl").write_text("".join(json.dumps(x,ensure_ascii=False)+"\n" for x in res), encoding="utf-8")
    print("导入", len(res))

if __name__ == "__main__": {"sheet":sheet,"ingest":ingest}[sys.argv[1]](*sys.argv[2:])
