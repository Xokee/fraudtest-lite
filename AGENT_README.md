# 给另一个 AI 的执行说明（lite）

这是 `fraudtest-lite` 轻量包；full 在 [Xokee/fraudtest](https://github.com/Xokee/fraudtest)。

## 数据

- MIDV 最终：`midv500_data/ts_lite_dev`（156）、`ts_lite_test`（104，是 full test 的子集，已随 full 跑过一次）；`prepared_lite` 是 260 源图+mask。
- fraudkit 最终：`fk_dev_blind`（147 case）、`fk_test_blind`（150 case，未跑）；源数据在 `fraudkit/data`。
- 标签：`labels_master.csv` 与 `manifests/`；**不要把这些发给模型**。
- 方法：`methods/fraudkit`、`methods/midv`。

## 约束

- 这是 full 的子集，**不是独立 benchmark**；最终结论用 full。
- 只用 dev 调参，test 只用一次；lite test 不要当新 held-out。
- 本地模型加 `--think false`。
- MIDV 和 fraudkit 不要混在同一次模型调用；它们的 prompt 不同。
- 只使用本机/内网模型；不要上传到外部服务。
- MIDV `unmodified` expected 只允许 pass；PA/PS/HS/KA 低质量帧会 retake，报告时单列。

## 覆盖

保留：MIDV 全部 10 条件、13 变体、4 类别（20/50 类）；fraudkit 4 数据集、23 doc、forgery 类型、PDF/图片、id_back。
仍缺：AI 局部/整图、真实打印/翻拍、真实换脸、R02、F04、I02、多页、PDF 伪造不足、L9 每组30、留出攻击 100。
