#!/usr/bin/env python3
"""Quality/tamper dual-axis runner for MIDV blind sets (local OpenAI-compatible model).

Usage:
  python run_dual.py ts_dev --model qwen3.5:4b --url http://localhost:11434/v1 --think false
It sends only the prompt and images (never labels) and writes results_dual.csv plus results_dual.meta.json.
"""
import argparse, base64, csv, datetime, hashlib, io, json, re, urllib.request
from pathlib import Path
from PIL import Image

def image_data(path):
    if path.suffix == ".pdf":
        import pypdfium2 as pdfium
        im = pdfium.PdfDocument(path.read_bytes())[0].render(scale=2).to_pil()
    else:
        im = Image.open(path)
    im = im.convert("RGB"); im.thumbnail((1800, 1800))
    b = io.BytesIO(); im.save(b, "JPEG", quality=92)
    return base64.b64encode(b.getvalue()).decode()

def image(path):
    return {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + image_data(path)}}

def last(pattern, text, default="error"):
    found = re.findall(pattern, text)
    return found[-1] if found else default

a = argparse.ArgumentParser()
a.add_argument("testset")
a.add_argument("--url", default="http://localhost:11434/v1")
a.add_argument("--model", required=True)
a.add_argument("--limit", type=int, default=0)
a.add_argument("--prompt-file", default="prompt_midv_dual.txt")
a.add_argument("--think", choices=["true", "false"], default="false")
x = a.parse_args()
prompt = Path(x.prompt_file).read_text(encoding="utf-8")
t = Path(x.testset); res = t / "results_dual.csv"
old = [r for r in csv.DictReader(open(res, encoding="utf-8"))] if res.exists() else []
old = [r for r in old if r.get("quality") != "error" and r.get("tamper") != "error"]
done = {r["id"] for r in old}
todo = [m for m in map(json.loads, open(t / "key.jsonl", encoding="utf-8")) if m["id"] not in done]
if x.limit: todo = todo[:x.limit]
fields = ["id", "quality", "tamper", "confidence", "location", "reason"]
with open(res, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fields); w.writeheader(); w.writerows(old)
    for i, m in enumerate(todo):
        try:
            imgs = [image_data(t / "blind" / n) for n in m["files"]]
            body = json.dumps({"model": x.model, "messages": [{"role": "user", "content": prompt, "images": imgs}],
                               "stream": False, "think": x.think == "true", "options": {"temperature": 0}}).encode()
            base = x.url.rstrip("/")
            if base.endswith("/v1"): base = base[:-3]
            req = urllib.request.Request(base + "/api/chat", body, {"Content-Type": "application/json"})
            text = json.load(urllib.request.urlopen(req, timeout=600))["message"]["content"]
            quality = last(r'"quality"\s*:\s*"(pass|retake)"', text)
            tamper = last(r'"tamper"\s*:\s*"(clear|suspected|confirmed)"', text)
            conf = last(r'"confidence"\s*:\s*"(high|medium|low)"', text, "-")
            loc = last(r'"location"\s*:\s*"([^"]*)"', text, "-")
        except Exception as e:
            quality, tamper, conf, loc, text = "error", "error", "-", "-", str(e)
        w.writerow(dict(id=m["id"], quality=quality, tamper=tamper, confidence=conf, location=loc,
                        reason=str(text).replace("\n", " ")[:500]))
        f.flush(); print(f"{i+1}/{len(todo)} {m['id']} quality={quality} tamper={tamper}", flush=True)
meta = {"script": "run_dual.py", "model": x.model, "url": x.url, "prompt_file": x.prompt_file,
        "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(), "think": x.think,
        "date": datetime.datetime.now().isoformat(timespec="seconds"), "testset": str(t),
        "limit": x.limit, "result_file": str(res), "rows": sum(1 for _ in open(res, encoding="utf-8")) - 1}
(t / "results_dual.meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(meta, ensure_ascii=False))
