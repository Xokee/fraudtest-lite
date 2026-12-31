# Results provenance

The result files intentionally contain only `id,decision,reason`; model/prompt/date were not stored in the CSV. This file records what is known.

## Full `ts_test`

- File: `midv500_data/ts_test/results.csv` (260 rows)
- Model: Ollama `qwen3.5:4b`
- Prompt: `prompt_midv.txt` (v1)
- Mode: `--think false`
- Run: 2026-12-30, full 260 cases, no `--limit`; test run once
- Known metrics: good 153/200, bad 43/60, good genuine 11/40
- `prompt_midv_v2.txt` was only a dev experiment and was not used for this recorded final test
- The file has no model/prompt/date columns; do not treat it as a controlled multi-model result table

## Lite `ts_lite_test`

- `midv500_data/ts_lite_test/results.csv` (104 rows)
- It is a **subset** of the full `ts_test` result rows, not a new model run
- Same model/prompt/mode; the report's metrics (anomaly 19/24, good alarm 15/80, unmodified pass 2/16, card 30%/full 8%) are calculated from these rows
- "Alarm" there means `review`/`reject`; `retake` is a separate action; pass=2/16 for unmodified

## Lite dev

- `midv500_data/ts_lite_dev/results.csv` has 20 rows; it is a small historical subset with 3 visible anomalies
- Other files (`results_qwen35_4b_nothink.csv`, `results_qwen35_97b_nothink_50.csv`, etc.) are exploratory runs; they do not form a controlled comparison
- Do not use lite dev for model ranking

## Fraudkit

- No local model run yet; `fk_dev_blind` / `fk_test_blind` are unrun
- The report's "fraudkit not run" is correct

## Provenance rule

For any new run, record: model name/tag, prompt file + version, think mode, date, case count, `--limit`, and result filename. Do not overwrite the final test result file.
