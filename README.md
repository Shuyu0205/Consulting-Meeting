# Consulting-Meeting
在和客户汇报沟通前，先深度模拟一遍

## CONTRA 6.0 · 管理咨询会谈推演

顾问可以在正式汇报前，用一份方案试着推动一次管理决策。先确定本次会议想谈成什么，再设定参会人的关注点、利益、关系和议题权限。会中对着原页回应质疑、主动澄清或暂缓承诺。离场后可以回看哪些条件已经满足，哪些还要上提，哪些页面需要改写。

**无需密钥即可走通本地演示。** 本仓库提供独立的 6.0 源码。内置虚构的财务共享方案与独立采购示例均由可审查的源码生成。没有客户文件、录音、模型权重、既往会谈数据或旧版服务。产品中的人物、立场和审批结果均为模拟。

## 安装与启动

目标平台为 Linux x86-64、CPython 3.12、Bash。使用已安装的 Python 3.12 和 venv。在 Debian 或 Ubuntu 上安装系统依赖，软件包名称以所用发行版为准。

```sh
sudo apt-get update
sudo apt-get install -y git libreoffice-impress fonts-noto-cjk fontconfig
python3.12 --version
soffice --version
fc-match 'Noto Sans CJK SC'
```

从仓库根目录运行以下步骤。已有代码可跳过克隆和切换目录。

```sh
git clone --branch main --single-branch https://github.com/Shuyu0205/Consulting-Meeting.git
cd Consulting-Meeting
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install --require-hashes --only-binary=:all: -r requirements.lock
python -m pip check
bash v6/run.sh
```

使用桌面浏览器打开 [http://127.0.0.1:3000/](http://127.0.0.1:3000/)。首次载入会调用本机 LibreOffice 生成放映画面。用 Ctrl+C 结束。端口冲突时可通过进程的 `PORT` 指定空闲端口。再次启动前先激活虚拟环境。

在当前发行版用 `python3` 指向 Python 3.12 也可以。基础运行不依赖 Node、数据库、外部推理服务或音频设备。正文为图片的演示文稿如需 OCR，请另装 Tesseract 和中文简体、英文语言包。提取的文字仅供定位，发生争议时请核对放映画面。

## 第一次体验

1. **会前准备**　下载内置 10 页虚构案例或上传自己有权处理的 PPTX。选择本次议题，核对页码。支持 40 MB、180 页以内的文件，也可使用 `contra.text/1` 文字摘录，摘录不带原页。
2. **参会沙盘**　加载经营层或跨部门预审，编辑 2 到 8 个席位。支持度、专业同意和批准权分别设置。可以把财务在“平台与投入”上的权限从建议改为专业同意，观察同一提案如何改变。右上角可保存会前草稿。
3. **正式会议**　点开依据页，翻看前后最多三页，放大并核注。点击接话、澄清或主动换题。用键盘输入后点发言，或按 Ctrl / ⌘ + Enter。完成一次发言后即可结束，单场最多 30 次顾问发言。
4. **离场复盘**　可在会中查看立场与权责、比较不同授权，把对照附到复盘。结束后导出包含原页的 HTML 报告及 Markdown 修订清单。假设对照仅重算已记录意见下的权责边界。

内置共享案例有本地规则推演。其他上传方案默认提供本地原页阅读、议题引导、核注与记录。对陌生方案的专业推理及口语事实核验仍需人工复核。不要依据推演审批、签约或测量客户真实态度。

## 模型与数据边界

- 服务器读取系统注入的凭证，或根目录的 `.env.local`。优先使用服务器密钥管理服务。可参考空白的 [.env.example](.env.example)。本地文件须归运行用户所有，权限限制为仅本人可读写，不能是符号链接。使用纯键值行，真实设置永远不要提交到 Git、发给聊天窗口或写在浏览器代码中。
- OpenAI 通过 `OPENAI_API_KEY` 访问官方 Responses API。兼容 Chat Completions 的其他服务通过 `CONTRA_TEAM_BASE_URL` 与 `CONTRA_TEAM_API_KEY` 在服务端成对配置，别名 TEAM 可替换。仅使用受信任的 HTTPS 端点。更改进程变量后重启服务。
- 点右上角模型设置，核实提供方、地址、凭证别名与模型。默认标识仅供填写参考，若该型号不可用，请手工改为项目允许的型号。选择本人项目有权使用、能按要求返回 JSON 的模型。测试连接会真实调用服务并可能计费。配置可读不代表模型可用、余额充足或联调成功。会谈保留实际返回的模型标识；版本不一致、引用无法核验或外部调用失败会明确中止本次推进，不会自动换用其他模型。
- 默认仅内置虚构案例具备外发资格。服务器可用进程变量 `CONTRA_AUTHORIZED_SHA256` 显式指定另行授权的 PPTX 文件摘要列表，使用逗号分隔。请将其留空进行本地试用。文件名和前端勾选无法单独授权。模型调用还需要用户主动确认。当次模型可能收到可见页文、目标、议题、参会资料、发言、核注和会谈历史，不发送 PPTX 原文件、放映图片、原始音频或未提交草稿。请勿在外部演示中添加真实客户资料。
- PPTX 由本机临时转换，隐藏页不作为提问依据。内容识别受字体、遮挡和排版影响。主动保存的会谈和沙盘位于当前浏览器的 IndexedDB 或本地存储中。导出文件可能含有原页和敏感信息。结束后按项目要求清理浏览器和下载文件。

## 普通话语音（可选）

先阅读 [第三方组件及使用条件](THIRD_PARTY.md)。确认有权使用相应版本后，在激活的虚拟环境中另装 ONNX Runtime。下载脚本需要 curl、sha256sum 和访问 Hugging Face 的权限。它会按固定版本下载并核对上游协议、词表与模型摘要。启动服务本身不会下载权重。

```sh
python -m pip install --require-hashes --only-binary=:all: -r requirements-speech.lock
bash scripts/setup-speech.sh
```

重启后通过 HTTPS 或 localhost 主动授权并启动听写。浏览器向同源服务器发送短音频，用户可停止、取消、改写转写草稿后手动提交。缺权限或模型时仍可键入。不要把语音测试样本加入仓库。

## 在干净检出中验证

测试需要系统 Chromium（Debian 软件包 `chromium`，路径 `/usr/bin/chromium`）。使用一次性非特权本地测试环境。测试启动独立的回环端口，不使用线上模型。不要在带真实凭证、浏览器档案或客户材料的机器上混跑测试。下列命令在已激活的虚拟环境里执行。

```sh
python -m pip install --require-hashes --only-binary=:all: -r requirements-test.lock
python -m pip check
python -B scripts/check.py
python -B scripts/check.py --full
```

基础检查通过实际启动脚本打开产品，走完经营层和独立上传两场会谈，并重新打开导出的报告。全量检查还包括议题和决策规则、供应商接口替身、授权隔离、沙盘窄屏、多角色权责对照、八人存档恢复、跨页与隐藏页。测试输出只写入被忽略的 `scratch/`。接口替身无法验证真实 GPT 的质量、成本或额度。

语音验收需另备由你授权的合成普通话 WAV，使用虚拟麦克风。先按上文启动已安装语音模型的服务，再运行 `python -B v6/tests/dictation.py 3000 scratch/voice /path/to/synthetic.wav`。该测试不验证物理麦克风。

## 单用户部署

1. 在隔离的 Linux 主机上，以非 root 用户按上面的步骤安装。建议在独立、可销毁且受资源限制的环境里渲染文档。保持 LibreOffice 与系统安全更新，不把它视为能隔离恶意文档的沙箱。
2. 将受信任的检出固定在已审核的提交。服务管理器以仓库根目录为工作目录，使用虚拟环境的 Python，启动命令为 `.venv/bin/python -B -m uvicorn v6.app:app --host 127.0.0.1 --port 3000 --workers 1 --no-access-log`。保持单进程以复用会话证据签名。使用独立的服务身份、私有临时目录和服务器端密钥注入。
3. 在本机验证 `GET /v6-api/status` 返回版本 6.0，访问根路径并走通内置案例。远程使用时放在强身份认证和 TLS 网关之后，禁用请求体日志和文档缓存。网关上传限制要允许 40 MB PPTX 及表单开销，并为渲染和推理预留时间。
4. 本程序没有内置账号隔离、企业审计或多租户计费控制。不要将端口直接暴露在公网，不要从仓库根目录启动静态文件服务。回退时在独立检出中安装目标提交匹配的锁文件并重启服务。

## 源码导航

| 路径 | 用途 |
| --- | --- |
| `v6/app.py`、`v6/engine/` | FastAPI、同源听写、PPTX 放映与可见内容核对 |
| `v6/web/` | 会前准备、沙盘、会议交互、语音草稿、离场报告 |
| `v6/schema.py`、`policy.py`、`provider.py` | 数据契约、依据检查、模型配置与请求 |
| `v6/deliberate.py`、`locator.py` | 本地推演、权责判断与议题定位 |
| `v6/synthetic.py`、`examples.py` | 两份纯虚构的可编辑方案，含表格与图表 |
| `v6/tests/`、`scripts/` | 可复现的离线检查与可选语音安装 |

Python 直接依赖见三个 `.in` 文件，完整解析版本和发行包 SHA-256 见对应 `.lock`。锁文件面向上述目标平台。系统软件和浏览器由操作系统维护。维护者如需有意更新锁文件，可使用 uv 0.13.9 执行 `uv pip compile --python-version 3.12 --generate-hashes --no-header --no-annotate -o requirements.lock requirements.in`，其余两项使用对应的文件名，并在提交前重新验证。
