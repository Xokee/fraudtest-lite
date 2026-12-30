#!/usr/bin/env python3
"""整理 MIDV-500 与 fraudkit 的清单、分组 split、统一标签。
不复制大文件：只建 symlink 和引用原文件的 manifest。可重复运行（覆盖生成物，不删源数据）。
"""
import csv, hashlib, json, os, random
from collections import Counter, defaultdict
from pathlib import Path

HOME = Path.home()
OUT = HOME / "fraudtest"
MIDV = HOME / "midv500_data"
FK = HOME / "Downloads" / "files (1)" / "fraudkit"
SEED_FK = 17


def write_jsonl(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")


def cat_midv(name):
    return "passport" if "passport" in name else "licence" if "drvlic" in name else "id" if "_id" in name else "other"


def fk_level(r, fmt):
    f = r.get("forgery") or r.get("variant")
    if f in ("full_generated", "consistent", "signature_swap"):
        return "reference"
    if f in ("mosaic", "occlusion", "watermark"):
        return "obvious"
    if f in ("viz_only", "expiry_extend", "mrz_checkdigit", "exif_editor"):
        return "rule"
    if f in ("pdf_edit", "pdf_overlay"):
        return "rule" if r.get("save") == "direct" else "visual"
    if f == "local_edit" and (fmt == "pdf" or r.get("field") == "total"):
        return "rule"
    return "visual"


def main():
    for p in ("manifests", "splits", "preview_assets/fraudkit_pdf", "fraudkit_dev", "fraudkit_test"):
        (OUT / p).mkdir(parents=True, exist_ok=True)
    for name, target in (("midv500_data", MIDV), ("fraudkit", FK)):
        link = OUT / name
        if not link.exists():
            link.symlink_to(target, target_is_directory=True)

    # ---------- MIDV ----------
    prepared = [json.loads(l) for l in (MIDV / "prepared_v1/manifest.jsonl").read_text(encoding="utf-8").splitlines()]
    cmap = json.loads((MIDV / "prepared_v1/condition_map.json").read_text(encoding="utf-8"))["assignment"]
    prep_by = {(r["group"], r["view"], r["variant"]): r for r in prepared}

    def midv_common(r, group, split, label, case_id, image_path, source_path, pair, source_testset, mask, src):
        bad = label == "visible_anomaly"
        expected = ["review", "reject"] if bad else (["pass", "retake"] if label == "quality_degraded" else ["pass"])
        kind = r.get("variant") if (bad or label == "quality_degraded") else "genuine"
        return dict(
            case_id=case_id, id=r.get("id"), source="midv", dataset="midv500", split=split,
            format="image", category=cmap[group]["category"], doc=cmap[group]["category"],
            label=label, truth="bad" if bad else "good", expected=expected,
            kind=kind, variant=r.get("variant"), condition=cmap[group]["condition"],
            view=r.get("view"), group=group, files=[r.get("file")] if r.get("file") else [],
            file=r.get("file"), image_path=image_path, preview_path=image_path,
            mask=mask, mask_path=(f"midv500_data/prepared_v1/{mask}" if mask else None),
            source_path=source_path, source_testset=source_testset, pair=pair,
            level="obvious" if bad else "-", prompt="prompt_midv.txt", is_back=False,
            split_rule="midv_split.py seed 9; 40% of each category by document class")

    midv_prepared = []
    for r in prepared:
        g = r["group"]; split = cmap[g]["split"]
        midv_prepared.append(midv_common(r, g, split, r["label"],
            f"midv_prepared:{g}:{r['view']}:{r['variant']}",
            f"midv500_data/prepared_v1/{r['file']}",
            r.get("source"), None, None, r.get("mask"), "prepared_v1"))

    midv_splits = {}
    for split, setname in (("dev", "ts_dev"), ("test", "ts_test")):
        key = [json.loads(l) for l in (MIDV / setname / "key.jsonl").read_text(encoding="utf-8").splitlines()]
        rows = []
        for k in key:
            parts = k["pair"].split("/")
            g, view = parts[1], parts[-1]
            variant = "original" if k["kind"] == "genuine" else k["kind"]
            label = "visible_anomaly" if k["truth"] == "bad" else ("unmodified" if k["kind"] == "genuine" else "quality_degraded")
            pr = prep_by.get((g, view, variant), {})
            f = k["files"][0]
            row = dict(k)
            row.update(
                source="midv", dataset="midv500", split=split, category=cmap[g]["category"],
                doc=cmap[g]["category"], condition=cmap[g]["condition"], group=g, view=view,
                variant=variant, label=label, file=f,
                case_id=f"midv_{split}:{k['id']}", image_path=f"midv500_data/{setname}/blind/{f}",
                preview_path=f"midv500_data/{setname}/blind/{f}",
                mask=pr.get("mask"), mask_path=(f"midv500_data/prepared_v1/{pr['mask']}" if pr.get("mask") else None),
                source_path=pr.get("source"), source_testset=k.get("source"),
                prompt="prompt_midv.txt", is_back=False,
                split_rule="midv_split.py seed 9; 40% of each category by document class")
            rows.append(row)
        midv_splits[split] = rows

    # ---------- fraudkit ----------
    fk_manifests = {}
    for ds in ("poa", "idpro", "idrules", "matrix"):
        fk_manifests[ds] = [json.loads(l) for l in (FK / "data" / ds / "manifest.jsonl").read_text(encoding="utf-8").splitlines()]

    # group-level split: poa layout3 held out; idpro 2 per doc; idrules 1 per forgery; matrix 40% per forgery
    rng = random.Random(SEED_FK)
    test_groups = set()
    split_rules = {
        "poa": "test = template layout3 (held-out layout); dev = layout0/1/2",
        "idpro": "test = 2 groups per document; dev = rest (group-level)",
        "idrules": "test = 1 group per forgery type; viz_only uses an id group so id_back is exercised; dev = rest (group-level)",
        "matrix": "test = 40% groups per forgery type; dev = rest (group-level)",
    }
    test_by_ds = {}
    for ds, rows in fk_manifests.items():
        groups = sorted({r["group"] for r in rows})
        if ds == "poa":
            test = sorted({r["group"] for r in rows if r.get("template") == "layout3"})
        else:
            test = []
            if ds == "idpro":
                by = defaultdict(list)
                for g in groups:
                    doc = next(r.get("doc") for r in rows if r["group"] == g)
                    by[doc].append(g)
                for doc in sorted(by):
                    gs = by[doc]; rng.shuffle(gs); test += gs[:2]
            elif ds == "idrules":
                by = defaultdict(list)
                for g in groups:
                    f = next((r.get("forgery") for r in rows if r["group"] == g and r.get("forgery")), None)
                    if f: by[f].append(g)
                for f in sorted(by):
                    gs = by[f]; rng.shuffle(gs); test += gs[:1]
            elif ds == "matrix":
                by = defaultdict(list)
                for g in groups:
                    f = next((r.get("forgery") or "" for r in rows if r["group"] == g), "")
                    by[f].append(g)
                for f in sorted(by):
                    gs = by[f]; rng.shuffle(gs); test += gs[:round(len(gs) * 0.4)]
            test = sorted(set(test))
            if ds == "idrules" and "license_viz_only_00" in test:
                test = sorted({("id_viz_only_00" if g == "license_viz_only_00" else g) for g in test})
        test_by_ds[ds] = test
        test_groups.update(test)

    fk_all = []
    for ds, rows in fk_manifests.items():
        for r in rows:
            g = r["group"]; split = "test" if g in test_groups else "dev"
            orig = r["file"]; fmt = "pdf" if orig.lower().endswith(".pdf") else "image"
            bad = r["label"] in ("forged", "visible_anomaly")
            expected = ["review", "reject"] if bad else (["pass", "retake"] if r["label"] == "quality_degraded" else ["pass"])
            kind = (r.get("forgery") or r.get("variant")) if (bad or r["label"] == "quality_degraded") else "genuine"
            path = f"fraudkit/data/{ds}/{orig}"
            mask = r.get("mask")
            fk_all.append(dict(
                case_id=f"fraudkit:{ds}:{orig}", source="fraudkit", dataset=ds, split=split,
                format=fmt, category=r.get("doc"), doc=r.get("doc"), label=r["label"],
                truth="bad" if bad else "good", expected=expected, kind=kind,
                forgery=r.get("forgery"), variant=None, condition=None, view=None, group=g,
                files=[orig], file=orig, image_path=(path if fmt == "image" else None),
                preview_path=(path if fmt == "image" else None),
                mask=mask, mask_path=(f"fraudkit/data/{ds}/{mask}" if mask else None),
                source_path=path, source_testset=None,
                pair=f"fraudkit_{split}/{g}/{fmt}/{r.get('post','')}//",
                level=(fk_level(r, fmt) if bad else "-"), prompt="fraudkit_default",
                is_back=(r.get("doc") == "id_back"),
                template=r.get("template"), style=r.get("style"), post=r.get("post"),
                capture=r.get("capture"), save=r.get("save"), field=r.get("field"),
                split_rule=split_rules[ds]))

    # ---------- write ----------
    write_jsonl(OUT / "manifests/midv_prepared.jsonl", midv_prepared)
    write_jsonl(OUT / "manifests/midv_dev.jsonl", midv_splits["dev"])
    write_jsonl(OUT / "manifests/midv_test.jsonl", midv_splits["test"])
    write_jsonl(OUT / "manifests/fraudkit_all.jsonl", fk_all)
    write_jsonl(OUT / "manifests/fraudkit_dev.jsonl", [r for r in fk_all if r["split"] == "dev"])
    write_jsonl(OUT / "manifests/fraudkit_test.jsonl", [r for r in fk_all if r["split"] == "test"])
    all_dev = midv_splits["dev"] + [r for r in fk_all if r["split"] == "dev"]
    all_test = midv_splits["test"] + [r for r in fk_all if r["split"] == "test"]
    write_jsonl(OUT / "manifests/all_dev.jsonl", all_dev)
    write_jsonl(OUT / "manifests/all_test.jsonl", all_test)
    write_jsonl(OUT / "manifests/all_cases.jsonl", all_dev + all_test)

    # fraudkit build_testset-compatible derived dirs (files referenced through ../fraudkit symlink)
    for split in ("dev", "test"):
        rows = []
        for r in fk_all:
            if r["split"] != split:
                continue
            ds = r["dataset"]; orig = r["file"]
            # start from original manifest row to preserve all fields
            base = next(x for x in fk_manifests[ds] if x["file"] == orig)
            x = dict(base)
            x["file"] = f"../fraudkit/data/{ds}/{orig}"
            if base.get("mask"):
                x["mask"] = f"../fraudkit/data/{ds}/{base['mask']}"
            x["split"] = split
            x["case_id"] = r["case_id"]
            rows.append(x)
        (OUT / f"fraudkit_{split}/manifest.jsonl").write_text(
            "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in rows), encoding="utf-8")

    # labels master
    fields = ["case_id", "source", "dataset", "split", "format", "category", "doc", "label", "truth",
              "expected", "kind", "forgery", "variant", "condition", "view", "level", "group",
              "files", "file", "image_path", "mask", "mask_path", "source_path", "pair", "prompt",
              "is_back", "template", "style", "post", "capture", "save", "field"]
    with open(OUT / "labels_master.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in all_dev + all_test:
            w.writerow({k: ("|".join(r.get(k) or []) if k == "files" else r.get(k)) for k in fields})

    split_info = {
        "seed": SEED_FK,
        "rules": split_rules,
        "test_groups_by_dataset": test_by_ds,
        "note": "group-level split; poa layout3 is held out; idrules/id_back stay with their group",
    }
    (OUT / "splits/fraudkit_split.json").write_text(json.dumps(split_info, ensure_ascii=False, indent=1), encoding="utf-8")

    def cnt(rows, k):
        return dict(Counter(str(r.get(k)) for r in rows))

    report = {
        "midv_prepared": len(midv_prepared),
        "midv_dev": len(midv_splits["dev"]), "midv_test": len(midv_splits["test"]),
        "fraudkit_all": len(fk_all),
        "fraudkit_dev": sum(1 for r in fk_all if r["split"] == "dev"),
        "fraudkit_test": sum(1 for r in fk_all if r["split"] == "test"),
        "all_dev": len(all_dev), "all_test": len(all_test), "all_cases": len(all_dev) + len(all_test),
        "fraudkit_cases_excluding_id_back": sum(1 for r in fk_all if not r["is_back"]),
        "fraudkit_id_back_files": sum(1 for r in fk_all if r["is_back"]),
        "midv_categories": cnt(midv_prepared, "category"),
        "midv_conditions": cnt(midv_prepared, "condition"),
        "midv_labels": cnt(midv_prepared, "label"),
        "fraudkit_datasets": cnt(fk_all, "dataset"),
        "fraudkit_docs": cnt(fk_all, "doc"),
        "fraudkit_forgery": cnt(fk_all, "forgery"),
        "fraudkit_labels": cnt(fk_all, "label"),
        "fraudkit_format": cnt(fk_all, "format"),
        "all_splits": cnt(all_dev + all_test, "split"),
    }
    (OUT / "splits/count_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
