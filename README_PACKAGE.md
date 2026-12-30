# fraudtest lite — 便携轻量包

这是 full 的**覆盖保持子采样**：566 个标注文件 / 557 个模型 case，约为 full 1,379 的 41%。

- MIDV：**260** 张 = 20 类 × 13 变体。选了 6 id / 5 licence / 6 passport / 3 other；10 个条件各 2 类；dev 156 / test 104。
- fraudkit：**306** 个标注文件（74 个 group；dev 153 / test 153）。覆盖 4 个数据集、23 个 doc、全部 forgery 类型、PDF/图片、id_back。
- 合并：masks 114、PDF 106、图片 460；dev 309 / test 257。
- 覆盖：MIDV 20/50 类；fraudkit 每个 doc/forgery/L9 组各 1 个 group（不是所有地区/身份）。与 full 相比，保留了全部 10 条件、13 变体、4 证件类别、4 数据集、23 doc、forgery 类型和 PDF/图片两条链路。

## 重要限制

1. **lite 是 full 的子集，不是独立 benchmark。** 如果你用 lite 的 test 调 prompt，就属于看了 full test 的一部分。最终结论仍以 full test 为准。
2. MIDV `ts_lite_test` 是 full `ts_test` 的子集，已经随 full test 跑过一次；不要把它当新的 held-out。fraudkit `fk_test_blind` 仍未跑。
3. 不要把 `preview.html`、`labels_master.csv`、`key.jsonl`、`manifests` 发给被测模型。
4. 本包不含 MIDV 原始 77GB，也不含 full 里的所有区域/身份/类别。
5. 本包不含虚拟环境；需要 Python + pillow/numpy/pypdfium2/pypdf/reportlab，本地模型加 `--think false`。

## 数据位置

- MIDV：`midv500_data/prepared_lite`（260 源图+mask）、`ts_lite_dev` / `ts_lite_test`（盲测集）。
- fraudkit：`fraudkit/data`（源数据子集）、`fk_dev_blind` / `fk_test_blind`（盲测集）。
- 标签：`labels_master.csv`、`manifests/`；预览：`preview.html`。
- 方法：`methods/fraudkit`、`methods/midv`。
- full：见 [Xokee/fraudtest](https://github.com/Xokee/fraudtest)。

## 运行

```bash
cd fraudtest/midv500_data
python run_local.py ts_lite_dev --model qwen3.5:4b --url http://localhost:11434/v1 \
  --prompt-file prompt_midv.txt --think false --limit 50
python eval.py ts_lite_dev
```

```bash
cd fraudtest
python tools/run_local.py fk_dev_blind --model qwen3.5:4b --url http://localhost:11434/v1 --think false --limit 20
python tools/eval.py fk_dev_blind
python tools/run_local.py fk_test_blind --model qwen3.5:4b --url http://localhost:11434/v1 --think false
python tools/eval.py fk_test_blind
```

本包的 `fk_dev_blind` / `fk_test_blind` 已组好；test 未跑。`tools/rules.py` 可先跑 PDF 规则基线。

## 覆盖缺口

与 full 相同的缺口仍在：PDF 伪造只有 full 的 165/270（lite 约为其一部分）、AI 局部/整图 0、真实打印/翻拍 0、真实换脸 0、R02 复用 0、F04 签名 0、I02 C2PA 0、多页 PDF 0；`rules.py` 只查 PDF 增量。详见 `COVERAGE.md`。
