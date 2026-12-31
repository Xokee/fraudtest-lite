# lite 覆盖范围

- 规模：**566 标注文件 / 557 模型 case**；MIDV 260、fraudkit 306；masks 114、PDF 106、图片 460；dev 309 / test 257。
- 选择：MIDV 20 类 ×13（6 id / 5 licence / 6 passport / 3 other；10 条件各 2 类；dev 156 / test 104）；fraudkit 74 组（poa 24、idpro 6、idrules 10/11、matrix 40；dev/test 153/153）。
- 保留：全部 10 条件、13 变体、4 证件类别；fraudkit 4 数据集、23 doc、全部 forgery、PDF/图片、id_back；L9 的 PDF/图像组 + supplementary + blank 各 1 组。
- 减少：MIDV 只 20/50 类；fraudkit 每类只 1 个地区/身份/group；不是 full 的所有样本。
- 局限：**是 full 的子集，不是独立 test**。full test 的 MIDV 已跑过；lite test 不是新 held-out。
- 缺口：与 full 相同：PDF 165/270、AI 局部/整图 0、真实打印/翻拍 0、真实换脸 0、R02 0、F04 0、I02 0、多页 0、L9 每组 30 / 留出攻击 100 未达到、规则代码只 PDF 增量。
- 完整覆盖对照：[Xokee/fraudtest/COVERAGE.md](https://github.com/Xokee/fraudtest/blob/main/COVERAGE.md)。

## 7. 2026-12-31 report follow-up tools

Added scripts: `run_dual.py` (quality/tamper split), `midv_fullview.py` (full-view anomalies), `make_holdout.py` (new raw-condition true holdout), plus run metadata and metadata-only CI. These are **tools**; the new fullview/holdout samples and dual model results are not generated or included in v1.0 yet.
