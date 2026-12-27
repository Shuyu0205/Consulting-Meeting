# CONTRA 中国好客户 6.15

## 进入会谈

在私有预览首页打开右上角的「模型设置」。可选 OpenAI 或已在服务端配对的兼容服务。默认模型 ID 沿用 6.6 的 gpt-6.2-sol。点「获取模型」只查询目录，也可手填 ID。模型目录可见不保证支持特定的推理请求。「测试推理」会单独确认，使用无客户资料的样例，会产生 API 用量。无需先测试才能进入会议。

1. 在「应用于」选择会议默认或单席。会议默认模型负责议题分析，未单独指定的领导跟随默认型号。3–8 位领导分别研读方案、提出意见、核对依据。
2. 点「导入方案」选择 PPTX 或带文字层的 PDF。限 100 页、25 MiB，至多 82,000 字，每页至多 9,000 字，原页图总计不超过 48 MiB。仅支持可提取文字，无 OCR。设定审议目标、边界与席间权责，然后进入会谈。
3. 点击原页可以放大、标注、引用。可先写自由陈述。阶段随发言推进，无真实倒计时。语音听写需要浏览器许可和可选的本机语音资源，停止后可编辑。录音不会送给外部模型。
4. 进会和打字都不调用外部推理。第一次提交时，先核对文件、目标和模型列表。确认你有权限且接受计费后才勾选「授权并提交本次发言」。已授权后，每次提交都会产生新的模型用量。也可先在顶部点「外发关闭」只授权，不提交。会中切换模型、刷新、换材料需要重新确认。最长两小时，关闭外发可停止后续请求。
5. 只有与议题相关、经核验的意见才能公开。插问和主稿分开编辑。会中保留会议目标、立场、已提交发言、原页和草稿。模型失败或 ID 不匹配时停止，不另选模型。取消无法撤回已发出的请求。离场时可导出纪要，纪要含原文、标注和已提交记录，按材料密级保管。

## 数据与费用

用户确认后，外部服务按角色和步骤接收可提取的方案文字、决策背景、席位与关系信息、已提交发言和必要的历史判断。不同服务商可分别收到处理所需的上下文。原文件、图片、草稿和私人标注不会自动外发。单个发言可能调用模型多次。首轮预计请求数为 1 + 席数 ×（研读段数 + 2），后续为 1 + 席数 × 2。三席单段材料首轮预计 10 次，之后每轮 7 次。长方案、较多席位会增加费用。以服务商账单为准。只想看流程时使用独立的「情景演示」，其中发言和反应来自虚构脚本。

正式入口不加载本地小语言模型。仅听写和文档渲染用本地计算。上传与会谈只放在服务器内存中，重启或长时间未操作可能过期。草稿和会谈恢复信息仅存当前标签页。密钥仅在服务端配置，授权令牌不写入浏览器存储。请使用受信任的单用户环境，不要直接在公网开放本服务。

## 在自己的 Linux 工作站运行

私有预览已有独立安装，不用重复这些步骤。源码包不含任何密钥、私有配置、历史版本、模型或用户文件。

在 Linux x86-64、Python 3.12 环境中准备 Bash、libseccomp2、LibreOffice Impress 和中文字体。第三方说明见 THIRD_PARTY.md。仅本地运行时执行

    python3.12 -m venv .venv
    .venv/bin/python -m pip install --require-hashes -r requirements.lock
    bash start615.sh

在启动服务的同一台电脑上访问 http://127.0.0.1:3615/ 。启动脚本不会测试模型。OpenAI 使用服务端绑定的 OPENAI_API_KEY。兼容 Chat Completions 服务商必须由服务所有者绑定一对独立的 CONTRA_TEAM_BASE_URL 和 CONTRA_TEAM_API_KEY，可用不同的 TEAM 名称区分。配置变化后重启服务。只选择支持 JSON 响应的模型，OpenAI 模型还须支持 Responses 和结构化输出。不要在网页、聊天、日志或公开仓库中输入凭证。可选的普通话听写按 scripts/setup-speech.sh 和 requirements-speech.lock 的说明准备，在浏览器显式授权。

## 无费用验证

在源码目录安装 requirements-test.lock。浏览器测试使用 /usr/bin/chromium。所有模型响应和凭证均为测试替身，未调用收费接口。

    .venv/bin/python -m pip install --require-hashes -r requirements-test.lock
    .venv/bin/python -m unittest v6.tests.test_gateway615 v6.tests.test_council615 v6.tests.test_context614 experiments.test_workroom experiments.test_choice613 experiments.test_folios613
    .venv/bin/python -m experiments.provider_browser615
    .venv/bin/python -m experiments.room615_browser

可选的单文件情景演示生成命令为 `python3 scripts/portable615.py CONTRA-6.15.html`。它不支持登录模型服务或导入方案。
