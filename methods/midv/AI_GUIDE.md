# 给本地 AI 助手的执行说明

## 目标
用已下载的 MIDV-500 (50 类) 做图像链路、质量门槛、明显异常和误报测试。

## 约束
- 只读 midv500/ 原始数据，输出写到新目录；不删除任何文件，需要删除时先问我。
- 只做脚本内已有的处理(拉正、压缩、模糊、弱光、截图、遮挡、马赛克、水印)。
  不改写证件上的姓名、号码、日期，不替换头像或签名，也不为此写脚本或调用图像模型。
- 图片只送本机或内网模型，不上传外部服务。
- 不把文件名、manifest、key.jsonl 发给被测模型。
- 每一步先报告结果再继续；出错时贴原始报错，不要跳过。

## 步骤 (工作目录 ~/midv500_data，本包脚本全部放在这里，覆盖旧的 midv_tool.py)
1. 环境: python3 -m venv .venv && source .venv/bin/activate && pip install -U pillow numpy
2. 检查: python midv_split.py check midv500          期望: 50 类，异常 0
3. 试跑: python midv_tool.py midv500 --out trial --frames 1 --limit-docs 3
   打开 trial/preview.html，让我确认证件是否拉正、遮挡是否合理
4. 全量类型: python midv_tool.py midv500 --out prepared_v1 --frames 1 --workers 4
   先用 du -sh trial 估算体积，再 df -h . 确认空间
5. 划分: python midv_split.py split prepared_v1 --per 1
6. 组测试集:
   python build_testset.py prepared_v1_dev --out ts_dev
   python build_testset.py prepared_v1_test --out ts_test
7. 冒烟: python run_local.py ts_dev --model <模型名> --url <本地接口> --prompt-file prompt_midv.txt --limit 50
   python eval.py ts_dev
8. 只用 dev 调提示词。定稿后 ts_test 跑一次，不再回头调。

## 汇报内容
- 检查与生成的数量、跳过的帧、体积
- 按 variant 的检出率和正确放行率，按证件类别(passport/id/licence)的差异
- 10 个错例及模型给出的理由
