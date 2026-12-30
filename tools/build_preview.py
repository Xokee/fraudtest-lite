#!/usr/bin/env python3
"""Render fraudkit PDF thumbnails, add preview_path, write preview.html and dataset_catalog.json."""
import csv, hashlib, html, json, os
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from urllib.parse import quote
import pypdfium2 as pdfium

HOME = Path.home()
OUT = Path("/Users/zokeechen/fraudtest_lite_portable/fraudtest")
MIDV = Path("/Users/zokeechen/fraudtest_lite_portable/fraudtest/midv500_data")


def read_jsonl(p):
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines()]


def write_jsonl(p, rows):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")


def render_pdf(pdf: Path, out: Path):
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists() and out.stat().st_size > 0:
        return True
    try:
        doc = pdfium.PdfDocument(pdf.read_bytes())
        im = doc[0].render(scale=1.25).to_pil().convert("RGB")
        im.thumbnail((480, 480))
        im.save(out, "JPEG", quality=82)
        doc.close()
        return True
    except Exception as e:
        print("PDF render failed", pdf, e)
        return False


def main():
    all_rows = read_jsonl(OUT / "manifests/all_cases.jsonl")
    thumb_dir = OUT / "preview_assets/fraudkit_pdf"
    ok = fail = 0
    for r in all_rows:
        if r["format"] == "pdf" and r["source"] == "fraudkit":
            src = OUT / r["source_path"]
            name = hashlib.sha1(r["source_path"].encode()).hexdigest()[:16] + ".jpg"
            dst = thumb_dir / name
            if render_pdf(src, dst):
                ok += 1
            else:
                fail += 1
            r["image_path"] = f"preview_assets/fraudkit_pdf/{name}"
            r["preview_path"] = f"preview_assets/fraudkit_pdf/{name}"
    print("pdf thumbs ok/fail", ok, fail)

    write_jsonl(OUT / "manifests/all_cases.jsonl", all_rows)
    write_jsonl(OUT / "manifests/all_dev.jsonl", [r for r in all_rows if r["split"] == "dev"])
    write_jsonl(OUT / "manifests/all_test.jsonl", [r for r in all_rows if r["split"] == "test"])
    write_jsonl(OUT / "manifests/fraudkit_all.jsonl", [r for r in all_rows if r["source"] == "fraudkit"])
    write_jsonl(OUT / "manifests/fraudkit_dev.jsonl", [r for r in all_rows if r["source"] == "fraudkit" and r["split"] == "dev"])
    write_jsonl(OUT / "manifests/fraudkit_test.jsonl", [r for r in all_rows if r["source"] == "fraudkit" and r["split"] == "test"])
    write_jsonl(OUT / "manifests/midv_dev.jsonl", [r for r in all_rows if r["source"] == "midv" and r["split"] == "dev"])
    write_jsonl(OUT / "manifests/midv_test.jsonl", [r for r in all_rows if r["source"] == "midv" and r["split"] == "test"])

    fields = ["case_id", "source", "dataset", "split", "format", "category", "doc", "label", "truth",
              "expected", "kind", "forgery", "variant", "condition", "view", "level", "group",
              "files", "file", "image_path", "preview_path", "mask", "mask_path", "source_path",
              "pair", "prompt", "is_back", "template", "style", "post", "capture", "save", "field"]
    with open(OUT / "labels_master.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in all_rows:
            w.writerow({k: ("|".join(r.get(k) or []) if k == "files" else r.get(k)) for k in fields})

    # ---------- preview html ----------
    cnt = lambda key: dict(Counter(str(r.get(key)) for r in all_rows))
    midv = [r for r in all_rows if r["source"] == "midv"]
    fk = [r for r in all_rows if r["source"] == "fraudkit"]
    summary = {
        "all": len(all_rows), "midv": len(midv), "fraudkit": len(fk),
        "model_cases": sum(1 for r in all_rows if not r.get("is_back")),
        "masks": sum(1 for r in all_rows if r.get("mask")),
        "midv_dev": sum(1 for r in midv if r["split"] == "dev"),
        "midv_test": sum(1 for r in midv if r["split"] == "test"),
        "fk_dev": sum(1 for r in fk if r["split"] == "dev"),
        "fk_test": sum(1 for r in fk if r["split"] == "test"),
    }

    def opts(vals):
        return "".join(f'<option value="{html.escape(v)}">{html.escape(v)}</option>' for v in sorted(set(vals)))

    cards = []
    for r in all_rows:
        img = r.get("preview_path") or r.get("image_path")
        if not img:
            continue
        link = r["source_path"] if r["source"] == "fraudkit" else (r.get("image_path") or r.get("source_path"))
        if r.get("format") == "pdf" and r["source"] == "fraudkit":
            link = r["source_path"]
        kind = r.get("forgery") or r.get("variant") or r.get("kind") or ""
        cond = r.get("condition") or ""
        expected = ",".join(r.get("expected") or [])
        title = f'{r["case_id"]} | {r["source"]}/{r["dataset"]} | {r["split"]} | {r["label"]}'
        cards.append(
            f'<a class="card" href="{quote(link)}" target="_blank" '
            f'data-source="{html.escape(r["source"])}" data-split="{r["split"]}" '
            f'data-dataset="{html.escape(r["dataset"])}" data-label="{html.escape(r["label"])}" '
            f'data-format="{r["format"]}" data-category="{html.escape(str(r.get("category") or ""))}" '
            f'data-kind="{html.escape(kind)}" title="{html.escape(title)}">'
            f'<img loading="lazy" src="{quote(img)}" alt="{html.escape(str(r["case_id"]))}">'
            f'<div class="cap"><b>{html.escape(r["case_id"])}</b>'
            f'<span>{html.escape(r["source"])} · {html.escape(r["dataset"])} · {html.escape(r["split"])}</span>'
            f'<span class="pill">{html.escape(r["label"])}</span>'
            f'<span>{html.escape(kind)} {html.escape(cond)} {html.escape(r.get("view") or "")}</span>'
            f'<span>expected: {html.escape(expected)}</span>'
            f'<span class="muted">{html.escape(str(r.get("category") or r.get("doc") or ""))}</span>'
            f'</div></a>'
        )

    page = f"""<!doctype html>
<html lang="zh"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Fraud Detection Dataset Preview</title>
<style>
body{{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;margin:0;background:#f6f7f9;color:#1f2937}}
header{{padding:24px 28px 8px}} h1{{margin:0 0 8px;font-size:24px}}
.warn{{background:#fff7ed;border:1px solid #fdba74;padding:10px 14px;border-radius:8px;margin:10px 0 16px}}
.stats{{display:flex;flex-wrap:wrap;gap:10px;margin:14px 0}} .stat{{background:#fff;border:1px solid #e5e7eb;border-radius:10px;padding:10px 14px;min-width:130px}}
.stat b{{display:block;font-size:22px}} .stat span{{color:#6b7280;font-size:13px}}
.filters{{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:14px 0 8px;position:sticky;top:0;background:#f6f7f9;padding:8px 0;z-index:3}}
select,input{{font-size:13px;padding:6px 8px;border:1px solid #d1d5db;border-radius:6px;background:#fff}}
button{{font-size:13px;padding:6px 10px;border:1px solid #d1d5db;border-radius:6px;background:#fff;cursor:pointer}}
#count{{color:#6b7280;font-size:13px;margin:4px 0 12px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(190px,1fr));gap:12px;padding:0 28px 40px}}
.card{{display:flex;flex-direction:column;background:#fff;border:1px solid #e5e7eb;border-radius:10px;overflow:hidden;text-decoration:none;color:inherit}}
.card img{{width:100%;height:150px;object-fit:contain;background:#f3f4f6}}
.card .cap{{padding:8px;display:flex;flex-direction:column;gap:3px;font-size:11px;line-height:1.35}}
.card .cap b{{font-size:10px;font-weight:600;word-break:break-all}} .pill{{display:inline-block;background:#eef2ff;color:#3730a3;border-radius:4px;padding:1px 5px;align-self:flex-start}}
.muted{{color:#9ca3af}} .hidden{{display:none!important}}
.legend{{padding:0 28px 10px;font-size:12px;color:#4b5563}} a{{color:#2563eb}}
</style></head><body>
<header><h1>Fraud Detection Dataset Preview</h1>
<div class="legend">本页展示的是带标签的数据预览（ground truth），只用于理解和挑样本；<b>不要把本页、manifest 或 key.jsonl 发给被测模型</b>。模型只应看到 blind 图片和提示词。</div>
<div class="warn">覆盖：MIDV-500 真实证件图像链路/画质/明显异常；fraudkit 合成证件与地址证明、局部改字、整图生成、PDF 结构、换照/换签名、复用与翻拍模拟。总计 {summary['all']} 个标注文件 / {summary['model_cases']} 个模型 case（9 个身份证背面文件是配对附件，不计 case）。</div>
<div class="stats">
<div class="stat"><b>{summary['all']}</b><span>标注文件 (dev+test)</span></div>
<div class="stat"><b>{summary['model_cases']}</b><span>模型 cases（排除 id_back）</span></div>
<div class="stat"><b>{summary['midv']}</b><span>MIDV curated（dev {summary['midv_dev']} / test {summary['midv_test']}）</span></div>
<div class="stat"><b>{summary['fraudkit']}</b><span>fraudkit（dev {summary['fk_dev']} / test {summary['fk_test']}）</span></div>
<div class="stat"><b>{summary['masks']}</b><span>mask 文件</span></div>
</div>
<div class="filters">
<select id="source"><option value="">source: all</option>{opts([r['source'] for r in all_rows])}</select>
<select id="split"><option value="">split: all</option>{opts([r['split'] for r in all_rows])}</select>
<select id="dataset"><option value="">dataset: all</option>{opts([r['dataset'] for r in all_rows])}</select>
<select id="format"><option value="">format: all</option>{opts([r['format'] for r in all_rows])}</select>
<select id="label"><option value="">label: all</option>{opts([r['label'] for r in all_rows])}</select>
<select id="category"><option value="">category: all</option>{opts([str(r.get('category') or '') for r in all_rows])}</select>
<select id="kind"><option value="">kind/forgery: all</option>{opts([(r.get('forgery') or r.get('variant') or r.get('kind') or '') for r in all_rows])}</select>
<input id="q" placeholder="搜索 case_id / group / doc">
<button id="reset">重置</button>
</div>
<div id="count"></div>
<div class="grid">{''.join(cards)}</div>
<script>
const cards=[...document.querySelectorAll('.card')], fields=['source','split','dataset','format','label','category','kind'];
const sel={{}}; fields.forEach(k=>sel[k]=document.getElementById(k));
const q=document.getElementById('q'), count=document.getElementById('count');
function apply(){{
  const text=q.value.trim().toLowerCase(); let n=0;
  for(const c of cards){{
    let ok=true;
    for(const k of fields){{ const v=sel[k].value; if(v && c.dataset[k]!==v){{ok=false;break;}} }}
    if(ok && text && !(c.title.toLowerCase().includes(text) || c.textContent.toLowerCase().includes(text))) ok=false;
    c.classList.toggle('hidden',!ok); if(ok)n++;
  }}
  count.textContent=`显示 ${{n}} / ${{cards.length}} 条`;
}}
fields.forEach(k=>sel[k].addEventListener('change',apply)); q.addEventListener('input',apply);
document.getElementById('reset').onclick=()=>{{fields.forEach(k=>sel[k].value='');q.value='';apply();}};
apply();
</script>
</body></html>"""
    (OUT / "preview.html").write_text(page, encoding="utf-8")

    # ---------- catalog ----------
    def cntsrc(rows, k):
        return dict(Counter(str(r.get(k)) for r in rows))

    raw_tif = sum(1 for _ in (MIDV / "midv500").rglob("*.tif"))
    raw_json = sum(1 for _ in (MIDV / "midv500").rglob("*.json"))
    raw_videos = sum(1 for p in (MIDV / "midv500").rglob("*") if p.suffix.lower() in (".mp4", ".mov"))
    raw_zips = len(list((MIDV / "midv500").glob("*.zip")))
    catalog = {
        "schema": "fraudtest-bundle-v1",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "root": str(OUT),
        "sources": {
            "midv": {"raw_root": str(MIDV / "midv500"), "prepared": str(MIDV / "prepared_v1"),
                     "dev": str(MIDV / "ts_dev"), "test": str(MIDV / "ts_test")},
            "fraudkit": {"root": str(OUT / "fraudkit")},
        },
        "totals": {
            "labeled_files": len(all_rows), "model_cases_excluding_id_back": summary["model_cases"],
            "midv_cases": len(midv), "fraudkit_cases": len(fk),
            "masks": summary["masks"], "pdf": sum(1 for r in all_rows if r["format"] == "pdf"),
            "images": sum(1 for r in all_rows if r["format"] == "image"),
            "dev_files": sum(1 for r in all_rows if r["split"] == "dev"),
            "test_files": sum(1 for r in all_rows if r["split"] == "test"),
            "fraudkit_id_back_files": sum(1 for r in fk if r.get("is_back")),
        },
        "midv": {
            "prepared_cases": len(read_jsonl(OUT / "manifests/midv_prepared.jsonl")),
            "dev_cases": summary["midv_dev"], "test_cases": summary["midv_test"],
            "document_classes": 50, "conditions": cntsrc(midv, "condition"), "variants": cntsrc(midv, "variant"),
            "labels": cntsrc(midv, "label"), "categories": cntsrc(midv, "category"),
            "raw": {"classes": 50, "tif": raw_tif, "json": raw_json, "videos": raw_videos, "zips": raw_zips},
        },
        "fraudkit": {
            "all_files": len(fk), "dev_files": summary["fk_dev"], "test_files": summary["fk_test"],
            "datasets": cntsrc(fk, "dataset"), "docs": cntsrc(fk, "doc"), "forgery": cntsrc(fk, "forgery"),
            "labels": cntsrc(fk, "label"), "formats": cntsrc(fk, "format"),
            "test_groups": json.loads((OUT / "splits/fraudkit_split.json").read_text(encoding="utf-8"))["test_groups_by_dataset"],
        },
        "all": {"dev_files": sum(1 for r in all_rows if r["split"] == "dev"),
                "test_files": sum(1 for r in all_rows if r["split"] == "test"),
                "dev_model_cases": sum(1 for r in all_rows if r["split"] == "dev" and not r.get("is_back")),
                "test_model_cases": sum(1 for r in all_rows if r["split"] == "test" and not r.get("is_back"))},
        "files": {
            "midv_prepared": "manifests/midv_prepared.jsonl", "midv_dev": "manifests/midv_dev.jsonl",
            "midv_test": "manifests/midv_test.jsonl", "fraudkit_all": "manifests/fraudkit_all.jsonl",
            "fraudkit_dev": "manifests/fraudkit_dev.jsonl", "fraudkit_test": "manifests/fraudkit_test.jsonl",
            "all_dev": "manifests/all_dev.jsonl", "all_test": "manifests/all_test.jsonl",
            "labels_master": "labels_master.csv", "preview": "preview.html",
            "fraudkit_dev_manifest": "fraudkit_dev/manifest.jsonl", "fraudkit_test_manifest": "fraudkit_test/manifest.jsonl",
            "fraudkit_split": "splits/fraudkit_split.json", "count_report": "splits/count_report.json",
        },
        "raw_counts": {"midv500": {"tif": raw_tif, "json": raw_json, "videos": raw_videos, "zips": raw_zips},
                       "midv2019_partial_images": sum(1 for _ in (MIDV / "midv2019/images").rglob("*.tif"))},
        "archive_not_in_bundle": {
            "old_midv_prepared": str(HOME / "prepared"), "trial": str(MIDV / "trial"),
            "midv2019_partial": str(MIDV / "midv2019"),
            "address_proof_sample_kit": str(HOME / "Downloads/address_proof_sample_kit"),
            "address_proof_sample_kit_v2": str(HOME / "Downloads/address_proof_sample_kit_v2"),
            "poa_sample_kit": str(HOME / "Downloads/files/poa_sample_kit"),
        },
        "baseline_results": {
            "model": "qwen3.5:4b, Ollama, --think false", "midv_prompt": "prompt_midv.txt",
            "midv_test": {"cases": 260, "valid": 260, "errors": 0, "good": "153/200", "bad": "43/60",
                          "good_genuine": "11/40", "note": "ts_test 已跑一次，不再回头调；这是 v1 基线"},
            "midv_dev_smoke_50": {"4b_prompt_v1": "7 errors, good 37/41, bad 6/9",
                                   "9.7b_prompt_v1": "8 errors, good 36/41, bad 6/9",
                                   "4b_prompt_v2": "8 errors, good 33/41, bad 9/9"},
        },
        "usage": {
            "development": "MIDV ts_dev + fraudkit_dev；只用 dev 调提示词/规则",
            "final_test": "MIDV ts_test（已盲化，已跑一次）；fraudkit_test 先用 fraudkit build_testset.py 组 blind 后再跑",
            "dont": "不要把 preview.html / labels_master.csv / key.jsonl 发给被测模型；测试集不要反复调参",
        },
        "preview": "preview.html",
    }
    (OUT / "dataset_catalog.json").write_text(json.dumps(catalog, ensure_ascii=False, indent=1), encoding="utf-8")
    print("done", summary)


if __name__ == "__main__":
    main()
