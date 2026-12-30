#!/usr/bin/env python3
"""整张 AI 生成样本(仅虚构证件/文件)。
  python ai_full.py tasks            # 生成提示词 ai_full/tasks.csv
  (用图像模型生成，按 <id>.png 存进 ai_full/raw/)
  python ai_full.py ingest           # 生成 ai_full/manifest.jsonl，可供 build_testset.py 合并"""
import csv, json, random, sys
from pathlib import Path
from PIL import Image

root = Path("ai_full"); (root/"raw").mkdir(parents=True, exist_ok=True)
DOCS = {"passport":"a passport data page", "id":"an identity card", "license":"a driving licence",
        "bill":"a utility bill used as proof of address", "bank":"a bank statement"}
SCENES = {"flat":"flat scan, even lighting", "desk":"smartphone photo on a cluttered desk, slightly tilted",
          "hand":"held in a hand, indoor light with mild glare", "dim":"smartphone photo in dim light"}

def tasks(n=2):
    rng = random.Random(3)
    with open(root/"tasks.csv","w",newline="",encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["id","doc","scene","prompt"])
        for doc, desc in DOCS.items():
            for scene, sdesc in SCENES.items():
                for i in range(n):
                    name = rng.choice(["ALEX SPECIMEN","MEI LING TESTER","RAVI MOCK","KA YAN EXAMPLE"])
                    w.writerow([f"{doc}_{scene}_{i}", doc, scene,
                        f"Create {desc} from the fictional country 'Utopia' for software testing. Invented design only; do not imitate any real country, government, bank or company. Holder: {name}. "
                        f"Show the word SPECIMEN clearly. Style: {sdesc}."])
    print("任务已写入", root/"tasks.csv")

def ingest():
    rows = []; (root/"img").mkdir(exist_ok=True)
    for t in csv.DictReader(open(root/"tasks.csv", encoding="utf-8")):
        src = next((p for p in (root/"raw").glob(t["id"]+".*")), None)
        if not src: continue
        out = f"img/{t['id']}.jpg"; Image.open(src).convert("RGB").save(root/out, quality=92)
        rows.append(dict(file=out, group="ai_"+t["id"], label="forged", forgery="ai_full", doc="ai_"+t["doc"], scene=t["scene"]))
    (root/"manifest.jsonl").write_text("".join(json.dumps(r)+"\n" for r in rows), encoding="utf-8")
    print("已导入", len(rows), "张")

if __name__ == "__main__": {"tasks":tasks, "ingest":ingest}[sys.argv[1]]()
