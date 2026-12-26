# 第三方组件与模型

此源码仓库不分发依赖包、模型权重、词表、办公软件、浏览器或字体。以下说明用于部署评估，不改变上游许可，也不代表对本项目代码授予新的许可。请按目标平台核对实际安装的发行包、随附声明和适用条款，特别是再次分发二进制文件时。

## Python 依赖

依赖的固定版本与发行包摘要见 [基础锁文件](requirements.lock)、[测试锁文件](requirements-test.lock) 和 [语音锁文件](requirements-speech.lock)。可在 PyPI 按包名和版本查询来源。下表汇总目标环境发行包的主要许可标识，不替代各自的许可全文。

| 包 | 主要许可 |
| --- | --- |
| fastapi、pydantic、pydantic-core、annotated-doc、annotated-types、anyio、h11、pyee | MIT |
| starlette、uvicorn、httpx、httpcore、click、idna、lxml、numpy | BSD-3-Clause |
| python-multipart、playwright、flatbuffers | Apache-2.0 |
| certifi | MPL-2.0 |
| typing-extensions、typing-inspection | PSF-2.0、MIT，分别适用 |
| greenlet | MIT 与 PSF-2.0 |
| python-pptx、xlsxwriter、Pillow | 分别为 MIT、BSD-2-Clause、MIT-CMU |
| onnxruntime、coloredlogs、humanfriendly、sympy、mpmath、protobuf | 前三项为 MIT，后三项为 BSD 系列，详见安装包 |
| packaging | Apache-2.0 或 BSD-2-Clause |
| [pypdfium2](https://github.com/pypdfium2-team/pypdfium2) | BSD-3-Clause 或 Apache-2.0，另见 PDFium 与附带组件许可 |

[PDFium](https://pdfium.googlesource.com/pdfium/+/refs/heads/main/LICENSE) 用于将本机生成的 PDF 转成页面并定位可见文字。其二进制发行版另有独立的依赖许可，包括字体与数据。请保留安装包中的 LICENSES、BUILD_LICENSES 及对应第三方声明。NumPy、Pillow、lxml、ONNX Runtime 和 Playwright 等发行包也可能包含其他项目，分发前检查各自 NOTICE 与 LICENSE 文件。此前版本依赖的 PyMuPDF 未包含在本发布版中。

## 系统组件

- [LibreOffice](https://www.libreoffice.org/about-us/licenses/) 通过独立进程处理 PPTX，主要采用 MPL 2.0，其他组件适用各自许可。
- [Noto CJK](https://github.com/notofonts/noto-cjk) 用于中文显示，遵循 SIL Open Font License 1.1。示例按字体名称引用，不嵌入字体文件。
- [Tesseract](https://github.com/tesseract-ocr/tesseract) 是可选的独立 OCR 进程，主体为 Apache-2.0。语言数据另按来源核实。
- [Chromium](https://www.chromium.org) 用于本地浏览器测试，主体为 BSD 系列许可，随附组件许可见发行包。

## 可选普通话听写

SenseVoiceSmall，作者为阿里巴巴集团 FunAudioLLM / FunASR 团队。[原始模型](https://huggingface.co/FunAudioLLM/SenseVoiceSmall) · [FunASR 模型开源协议 v1.1 及 SenseVoiceSmall 商用说明](https://github.com/QwenAudio/SenseVoice/blob/main/MODEL_LICENSE.md)

可选安装脚本从上游取得[固定版本的模型许可](https://huggingface.co/FunAudioLLM/SenseVoiceSmall/blob/3a2c3f2061d13149951b81310803041396fd224f/MODEL_LICENSE.md)，使用 [csukuangfj 发布的 sherpa-onnx INT8 转换版与词表](https://huggingface.co/csukuangfj/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17/tree/2365baeacb507f821a0c8120fcee3d484dba7a07)。模型、词表及转换包新增内容各依适用条款使用。安装前先核实使用权。保留上述署名、模型名称、来源和下载的 MODEL_LICENSE.md。运行程序不会自动下载模型，也不需要上传录音到外部语音服务。

外部语言模型 API 的调用另受相应服务商的账户、使用、付费和数据保留条款约束。
