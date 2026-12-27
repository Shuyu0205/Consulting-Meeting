# Consulting-Meeting

在和客户汇报沟通前，先深度模拟一遍

## CONTRA 中国好客户 6.15 · 多人会谈与 GPT

上传一份有权使用的咨询方案，设定本次汇报希望管理层判断的取舍。配置 3–8 位参会人的职责、影响力、初始态度与关系。正式会谈采用分席模型调用，保留方案原页、插问独立草稿、会中换模、语音输入和离场纪要。当前会议仅收集修订意见，无审批权。

- [使用、授权和费用说明](README615.md)
- [6.6 完整历史版本](https://github.com/Shuyu0205/Consulting-Meeting/tree/archive-6.6) · [6.6 原版说明](README-6.6.md)
- [第三方组件与安装边界](THIRD_PARTY.md)

### 首次运行

在 Linux x86-64 上准备 CPython 3.12、venv、Bash、LibreOffice Impress、libseccomp2 和中文字体。以普通用户在仓库根目录运行。

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install --require-hashes --only-binary=:all: -r requirements.lock
bash start615.sh
```

在运行服务的电脑上打开 [http://127.0.0.1:3615/](http://127.0.0.1:3615/)。沿用旧启动命令时，先激活虚拟环境，再执行 `bash v6/run.sh`，该入口默认在 3000 端口打开 6.15。请选择其中一种方式启动。端口已被占用时可运行 `PORT=3616 bash start615.sh` 并打开终端显示的地址。仅供单用户私有运行。请勿将个人凭证服务直接开放到公网。

### 先看流程

在首页选择「情景演示」，按「填入示例」体验插问、承接、主稿恢复和纪要导出。演示由虚构脚本驱动，不调用模型。也可以在装好 Python 的电脑上执行 `python3 scripts/portable615.py CONTRA-6.15.html` 生成离线演示文件。单文件模式没有上传、模型服务或语音服务。

### 使用正式会谈

1. 在服务端安全配置现有的 OpenAI 凭证，或配对独立的兼容服务地址与凭证。变量名见 [空白示例](.env.example)。不要将密钥写入网页、提交到仓库或发给其他人。
2. 进入「模型设置」获取模型列表或手填 ID。可单独设置某一席，也可让各席跟随默认型号。获取目录不做推理。「测试推理」需要单独确认计费。
3. 导入 PPTX 或带文字层的 PDF。可以使用 [虚构 PPTX](examples613/demo.pptx) 或 [同版 PDF](examples613/demo.pdf)。设置审议目标和参会沙盘后进入会谈。
4. 确认目标服务商和材料权限后提交发言。授权前不发送会谈材料。研读、议题分析、分席判断和证据核验可产生多次收费请求。模型切换需要重新授权，失败不自动改用其他模型。使用前请确认预算和保密要求。

公开仓库只提供可自行部署的源码。私有预览地址、个人凭证、会谈记录和客户文件不在仓库内。代码更新不会自动发布网站。

### 验证与版本

```sh
.venv/bin/python scripts/check.py
# 完整界面检查另需 /usr/bin/chromium
.venv/bin/python -m pip install --require-hashes --only-binary=:all: -r requirements-test.lock
.venv/bin/python scripts/check.py --full
```

这些检查使用虚构材料、冻结回执和模拟供应商响应，不评估真实模型回答质量。6.6 的原始提交及部署说明保存在 `archive-6.6`，可用 `git worktree add ../contra-6.6 origin/archive-6.6` 单独检出。6.7、6.8、6.9 的实验分支继续保留。
