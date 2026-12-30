# 开户文件欺诈检测测试包

全部样本为虚构内容，仅用于检测系统测试。

## 目录
    data/poa       地址证明: 12 类 x 5 地区，PDF + JPG
    data/idpro     虚构护照/身份证/驾照(徽标、签名、副照片、拍摄场景)
    data/idrules   虚构证件规则样本(MRZ、二维码、正反面)
    data/matrix    PDF L9、图像 L9 和补充攻击
    data/labels.csv  全部文件的标签总表
    tools/         脚本
    docs/          数据分类与标签、测试方案与预期、覆盖矩阵与缺口

## 快速开始 (macOS)
    python3 -m venv .venv && source .venv/bin/activate
    pip install -U pillow numpy pypdf pypdfium2 reportlab

    python tools/build_testset.py data/poa data/idpro data/idrules data/matrix --out testset_small --per-kind 3
    python tools/rules.py testset_small
    python tools/eval.py testset_small results_rules.csv
    python tools/run_local.py testset_small --url http://localhost:11434/v1 --model <你的多模态模型名>
    python tools/eval.py testset_small

先跑小集。没问题后去掉 --per-kind 跑全量(换一个 --out)。
run_local.py 需要支持图片输入的模型，接口为 OpenAI 兼容格式；中断后重跑会续跑并重试错误项。
--url 指向本机或内网地址时，数据不出网。

## 工具
| 脚本 | 用途 | 来源 |
|---|---|---|
| poa.py / id_pro.py / gen_id.py | 生成三类数据 | 本项目编写 |
| gen.py / fields.py | 公共函数、L9 样本、地区字段 | 本项目编写 |
| marks.py | 给 PDF/图片添加测试印记 | 本项目编写 |
| midv_tool.py / pack_sample.py | MIDV 处理与抽样打包(数据需自行下载) | 本项目编写 |
| print_capture.py | 打印-实拍流程 | 本项目编写 |
| ai_full.py | 整图 AI 生成任务与导入(需图像模型) | 本项目编写 |
| build_testset.py / rules.py / run_local.py / eval.py | 组测试集、基线规则、本地模型、评分 | 本项目编写 |
| midv500 (pip) | 下载 MIDV | 第三方 |
| fonts/ | 手写签名字体 | Google Fonts，上线或分发前请附 OFL 许可 |

## 重新生成
    python tools/poa.py --out data/poa2 --n 3 --marks watermark,paid
    python tools/id_pro.py --out data/idpro2 --identities 20
    python tools/gen_id.py --out data/idrules2 --n 3
    python tools/gen.py all --out data/l9 --n 6        # PDF/图像 L9 正交样本
    python tools/matrix.py --out data/matrix2
    python tools/midv_tool.py <midv500 目录> --out data/midv --frames 1 --views card

生成脚本需要中文 TrueType 字体。若提示找不到:
    export FRAUDKIT_FONT=/字体完整路径.ttf
在 macOS 上未实测。
