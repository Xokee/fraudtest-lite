# 数据生成 / 修改（PS 式处理）/ 评测方法

这里保存的是生成和修改数据用的脚本，不是数据本身。数据在 `~/fraudtest/fraudkit`、`~/fraudtest/midv500_data` 以及各自的 blind 目录。

## fraudkit 方法（`methods/fraudkit/`）

| 文件 | 作用 | 生成/修改什么 |
|---|---|---|
| `tools/poa.py` | 地址证明 PDF/JPG 生成 | 12 doc × 5 地区；genuine / local_edit / full_generated |
| `tools/id_pro.py` | 虚构证件图 | pro_passport / pro_id / pro_license；genuine / local_edit / photo_swap / signature_swap / full_generated |
| `tools/gen.py` | 通用 L9 PDF/图像生成 | 局部改字、覆盖、整份生成、AI 任务入口 |
| `tools/gen_id.py` | 证件规则样本 | viz_only / expiry_extend / photo_swap / consistent / mrz_checkdigit；身份证正反面 |
| `tools/matrix.py` | L9 正交矩阵 | PDF L9、图像 L9、floating / copy_move / exif、ai_tasks |
| `tools/marks.py` | 试用水印/付费印记等标记 | 在文件上叠加标记 |
| `tools/fields.py` | 地址证明字段/地区定义 | 生成器的字段模板 |
| `tools/print_capture.py` | 打印-实拍流程 | 真实打印/翻拍采集（需要相机/打印机） |
| `tools/ai_full.py` | 整图 AI 生成任务/导入 | 先 tasks 生成提示词，再用图像模型生成，最后 ingest |
| `tools/midv_tool.py` | fraudkit 自带的 MIDV 处理版本 | 拉正/画质/异常；与 `methods/midv/midv_tool.py` 是不同版本 |
| `tools/pack_sample.py` | 抽样打包 | 把 prepared 里的图片均衡打包 |
| `tools/build_testset.py` | 组盲测集 | 按 manifest 复制文件、生成 key.jsonl |
| `tools/rules.py` | 规则基线 | 仅 PDF 增量更新检查 |
| `tools/run_local.py` / `eval.py` | 本地模型与评分 | OpenAI 兼容接口 / 评分 |
| `tools/fonts/` | 生成器字体 | 4 个 ttf；生成脚本需要 |
| `docs/` | 测试方案、数据分类、覆盖矩阵与缺口 | 设计与缺口说明 |
| `data/matrix/ai_tasks/` | 36 个 AI 任务文件 | **只有任务，没有生成后的图像** |

生成示例（需要先装依赖；工作目录 `methods/fraudkit`）：

```bash
~/midv500_data/.venv/bin/python tools/poa.py --out data/poa2 --n 3 --marks watermark,paid
~/midv500_data/.venv/bin/python tools/id_pro.py --out data/idpro2 --identities 20
~/midv500_data/.venv/bin/python tools/gen_id.py --out data/idrules2 --n 3
~/midv500_data/.venv/bin/python tools/gen.py all --out data/l9 --n 6
~/midv500_data/.venv/bin/python tools/matrix.py --out data/matrix2
~/midv500_data/.venv/bin/python tools/ai_full.py tasks
# 图像模型生成后按 <id>.png 放入 ai_full/raw/，再：
~/midv500_data/.venv/bin/python tools/ai_full.py ingest
```

说明：

- 这些修改是 **PIL / reportlab 脚本化**的“PS 式操作”，不是 Photoshop 手工文件；可以批量重生成，带 mask / 字段标记。
- `local_edit` 是改字段；`pdf_edit` 是改 PDF 内容流；`pdf_overlay` 是覆盖层；`full_generated` 是模板整份生成；`photo_swap` / `signature_swap` 是合成图像，不是真实人脸/签名。
- **AI 局部重绘 / 整图 AI 生成尚未生成数据**：只有任务（`matrix/ai_tasks` 36 个）；`ai_full.py` 是整图任务的入口。需要你提供图像模型，且不要把 MIDV 真实证件喂给图像模型。
- `print_capture.py` 是真实打印/实拍流程，但包内没有跑出来的真实打印件；现有 `recapture_sim` 只是滤镜模拟。
- `rules.py` 只查 PDF 增量更新；EXIF/字体/OCR/二维码/MRZ 校验代码尚未接入。

## MIDV 方法（`methods/midv/`）

| 文件 | 作用 |
|---|---|
| `midv_tool.py` | 从原始 MIDV 抽帧、拉正、生成画质退化/遮挡/马赛克/水印 |
| `make_lean_midv.py` | 每类 1 个条件、保留 13 变体的 650 张精简抽样 |
| `midv_split.py` | 按证件类型 40% 划 dev/test |
| `build_testset.py` / `eval.py` / `run_local.py` | 组盲测集 / 评分 / 本地模型 |
| `prompt_midv.txt` / `prompt_midv_v2.txt` | 当前提示词与 dev 试验版 |
| `AI_GUIDE.md` | 给本地 AI 的执行说明 |
| `pack_sample.py` | 抽样打包 |

这些 MIDV 方法需要原始 `midv500` 数据（包内未放 77GB 原始数据，只放整理后的 650 张）；生成前先按 `AI_GUIDE.md` 下载/解压。

## 和测试矩阵的关系

- `fraudkit` 的生成器覆盖：当地证明/虚构证件、局部改字、PDF 覆盖、模板整份生成、换照/换签名、ID 规则（MRZ/有效期/一致性）、翻拍模拟、floating、copy_move、EXIF。
- `midv` 的生成器覆盖：真实证件图像链路、拉正、质量退化（重压缩/弱光/模糊/截图）、明显异常（遮挡/马赛克/整幅水印）。
- 未覆盖的生成/修改范围：AI 局部重绘、AI 整图、真实打印翻拍、真实换脸、跨账户复用、数字签名/C2PA、多页 PDF。详见 [COVERAGE.md](../COVERAGE.md) 和 `~/fraudtest/COVERAGE.md`。
