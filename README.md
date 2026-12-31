# fraudtest-lite

Fraud-detection **lite** dataset: a 566-file coverage-preserving subset of the full MIDV-500 + fraudkit test matrix. **Not an independent benchmark** — use the full test for final numbers.

- 566 labeled files / 557 model cases / 114 masks
- MIDV 260 (20 classes × 13 variants; 10 conditions; 4 categories)
- fraudkit 306 (4 datasets, 23 docs, all forgery types, PDF/image, id_back)
- dev 309 / test 257
- Full: [Xokee/fraudtest](https://github.com/Xokee/fraudtest)

## Download

The data is in **Releases** (`v1.0-lite`, 17 parts, ~278MB, `fraudtest_lite_part_*.zip` + `PACKAGE_INDEX.json`). Download all parts and unzip into one folder:

```bash
unzip 'fraudtest_lite_part_*.zip' -d ~/fraudtest_lite
cd ~/fraudtest_lite/fraudtest
```

The release includes `prepared_lite` / `ts_lite_*` / fraudkit source / `fk_*_blind` / methods / labels / preview / manifests. The full package has the complete raw-curated set.

## Use

See [README_PACKAGE.md](README_PACKAGE.md) and [AGENT_README.md](AGENT_README.md). For a model run use `--think false`; never send labels to the model; test once. Use only local/intranet models.

## Local review (clone + fetch release)

The git repo holds docs, labels, manifests, and methods; the image/PDF data is in the public Release. To review after cloning:

```bash
git clone https://github.com/Xokee/fraudtest-lite.git
cd fraudtest-lite
./scripts/review.sh --preview
```

`review.sh` downloads all release parts, verifies SHA256 against `PACKAGE_INDEX.json`, unzips into `.data/root/fraudtest/`, runs `tools/review.py` (writes `.data/REVIEW_REPORT.md`), and optionally opens `preview.html`. Needs `curl`, `unzip`, `python3`. The package README explains the data.

See [`REVIEW_NOTES.md`](REVIEW_NOTES.md) for the 2026-12-31 report validation and [`RESULTS_PROVENANCE.md`](RESULTS_PROVENANCE.md) for the known model/prompt behind the recorded MIDV results.

## Improvement tools (added 2026-12-31)

These are **tools**, not newly generated samples. The fullview/holdout data has not been added to a Release yet.

- `methods/midv/run_dual.py` + `prompt_midv_dual.txt` + `eval_dual.py`: run quality and tamper as separate judgments (pass/retake and clear/suspected/confirmed), so `retake` cannot hide tampering. Writes `results_dual.csv` + metadata; **not run yet** (Ollama was stopped).
- `methods/midv/midv_fullview.py`: apply mosaic/occlusion/watermark to the **full** view using the raw annotation quad; output manifest + masks + preview. Removes the "full=normal" shortcut. Requires the raw MIDV-500 (not in this repo).
- `methods/midv/make_holdout.py`: build a new true-only holdout from 2 capture conditions per class **not used** by `prepared_v1`. Requires raw MIDV-500.
- `run_local.py` now writes `results.meta.json` (model, prompt SHA, think, date, testset, rows).
- `tools/review.py --metadata-only` + `.github/workflows/validate.yml`: CI validates labels/manifests on every push without downloading the ~654MB release.

Commands (from `methods/midv`):

```bash
python run_dual.py ../../midv500_data/ts_dev --model qwen3.5:4b --think false
python eval_dual.py ../../midv500_data/ts_dev

python midv_fullview.py --prepared ../../midv500_data/prepared_v1 --raw-root ~/midv500_data --out ../../fullview_dev --split dev
python make_holdout.py --prepared ../../midv500_data/prepared_v1 --raw-root ~/midv500_data --out ../../holdout_true
```

The new fullview/holdout outputs must be generated before use; they are not part of the current v1.0 release. The report's remaining gaps (AI local/whole, real print/recapture, real face swap, R02/F04/I02, multi-page, extra rules) still require data generation/domain work.

## Coverage

See [COVERAGE.md](COVERAGE.md). Same gaps as full: AI local/full 0, real print/recapture 0, real face swap 0, R02/F04/I02/multi-page 0, PDF forgeries 165/270, L9 per-group 30 and holdout attack 100 not met.

## Data / license

MIDV-500 is third-party research data (Smart Engines); the original dataset terms apply. fraudkit is synthetic. See [DATA_LICENSES.md](DATA_LICENSES.md). Code is MIT.
