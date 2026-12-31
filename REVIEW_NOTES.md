# Validation of the 2026-12-31 evaluation report

The report matches the data almost everywhere. Verified by `tools/review.py` and spot checks:

## Confirmed

- Full: MIDV 650 / 50 classes × 13 images; 100 unmodified / 400 quality / 150 visible anomalies; 50 source frames; anomalies only in `card`; full-view anomalies 0; dev 390 / test 260; 10 conditions × 5 classes.
- Fraudkit: 729 files; 4 datasets; 23 docs; 195 groups; 288 genuine / 441 forged; 270 PDF / 459 images; 165 forged PDF; 9 id_back.
- Full fraudkit dev/test **files** 495/234; **model cases** 489/231.
- L9 image: 6 forged groups × 4; 3 AI groups absent. L9 PDF: 9 groups × 5. MIDV not in L9.
- Detection counts: F02 70 under direct+reprint (60 poa local_edit + 5 direct + 5 reprint; 5 scan excluded); F06/F07 75; C01 26 excludes the 10 genuine blank `total` rows (raw `field=total` 36); M01 90; M03 27; M04 12; M07 8; full_generated 153; consistent 6; signature_swap 18.
- Lite: 566 files / 557 cases / 114 generated masks; MIDV 260 (20 classes) + fraudkit 306 (125 genuine / 181 forged); dev 309 / test 257; lite test 104.
- Lite metrics: anomaly alarm 19/24; good alarm 15/80; unmodified pass 2/16 (retake 10, review 4, pass 2); card 30% / full 8%. "Alarm" = review/reject; retake is separate.
- `19_esp_drvlic` source avatar is already pixelated; mosaic on this class is confounded.
- The report's main conclusion (pipeline/quality/obvious/prompt/PDF rules; not real-world forgery-rate or expert-level) is correct.
- Fraudkit has not been run; MIDV `ts_test` has; lite test is a subset of the full test.

## Corrections / additions

1. **Other classes**: the report says "other 3 (47, 48, 49)". Actual `other` are `08_chn_homereturn`, `47_usa_bordercrossing`, `49_usa_ssn82`; `48_usa_passportcard` is `passport`. Category totals 19 id / 16 passport / 12 licence / 3 other are correct.
2. **Fraudkit dev/test 495/234** are file counts; model cases are 489/231 (9 id_back are paired attachments).
3. **F02 70 and C01 26** are criteria-dependent: raw `pdf_edit` + `poa local_edit` PDF is 75 (70 if scan PDFs excluded); raw `field=total` is 36 (26 if the 10 genuine blank rows excluded). The report's numbers are reproducible under its stated narrower rules.
4. **`run_dual.py` / `midv_fullview.py`** were absent when the report was written. They (plus `eval_dual.py`, `prompt_midv_dual.txt`, and `make_holdout.py`) have now been added under `methods/midv/`; the new fullview/holdout data and dual model results have **not** been generated yet.
5. **Masks**: the catalog's 280 = 268 generated/linked masks (150 MIDV + 118 fraudkit) + **12 AI-task masks** under `fraudkit/data/matrix/ai_tasks` (duplicated under `methods/`), which are future AI tasks, not generated samples. `all_cases` links 268; the 12 AI-task masks are the unlinked remainder. The report's 280 is the file count, not a count of generated labelled masks. Lite: 114 generated masks; 12 AI-task masks extra.
6. **`DATA_LICENSES.md`**: the old `fedotoff/midv500` link no longer resolves; replaced with the paper/Smart Engines attribution note and a warning to verify original terms.
7. **Results files** lacked model/prompt provenance; see `RESULTS_PROVENANCE.md`.

## Not yet implemented

`run_dual.py`, `midv_fullview.py`, and `make_holdout.py` are now in the repo, but the **new data and dual model runs are not**. Real print/recapture, AI repaint/whole generation, R02/F04/I02, multi-page bills, and extra rule checks remain recommendations. The repo does not claim them as done.
