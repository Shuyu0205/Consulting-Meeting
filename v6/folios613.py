"""Local slide handout for 6.13. No URLs, external providers, storage or OCR.

Only raster images leave the converter. Text must be drawn on the page; in
PowerPoint it must also match a complete paragraph on the corresponding slide.
This is a conservative import aid, not a hostile-file sandbox or a guarantee
about the accuracy of a PDF's character map.
"""
from __future__ import annotations

import ctypes
import errno
import io
import json
import math
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile
import threading
import zipfile

MIB = 1024 * 1024
MAX_FILE, MAX_PNG, MAX_PAGES = 25 * MIB, 48 * MIB, 60
_TIMEOUT = 90
_SLOT = threading.BoundedSemaphore(1)


class _Reject(ValueError):
    """Errors whose message is safe to show to the user."""


def render(filename: str, data: bytes, *, page_limit: int = MAX_PAGES) -> dict:
    """Return {title, pages, images}; images[i] is PNG bytes of page i+1.

    Call from a worker thread rather than blocking an asynchronous host.
    """
    if (not isinstance(filename, str) or len(filename) > 255 or
            re.search(r'[/\\:\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]', filename)):
        raise ValueError("请使用不带路径的文件名。")
    title, _, ext = filename.rpartition(".")
    ext = ext.lower()
    if not title.strip(" .") or ext not in ("pptx", "pdf"):
        raise ValueError("支持 .pptx 或带可选文字的 .pdf 文件。")
    if not isinstance(data, bytes) or not 0 < len(data) <= MAX_FILE:
        raise ValueError("请上传不超过 25 MiB 的非空文件。")
    if not data.startswith(b"%PDF-" if ext == "pdf" else b"PK\x03\x04"):
        raise ValueError("文件格式与扩展名不符，请重新导出。")
    if type(page_limit) is not int or not 1 <= page_limit <= 180:
        raise ValueError("页数上限无效。")
    if not _SLOT.acquire(blocking=False):
        raise ValueError("正在渲染另一份材料，请稍后重试。")
    try:
        with tempfile.TemporaryDirectory(prefix="folios613-") as tmp:
            work = Path(tmp).resolve()
            (work / ("input." + ext)).write_bytes(data)
            env = dict(HOME=tmp, TMPDIR=tmp, XDG_CACHE_HOME=tmp, LANG="C.UTF-8",
                       PATH=os.environ.get("PATH", os.defpath), SAL_USE_VCLPLUGIN="svp",
                       OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1")
            proc = subprocess.Popen([sys.executable, "-I", "-B", str(Path(__file__).resolve()), ext, str(page_limit)],
                                    cwd=work, env=env, start_new_session=True,
                                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL)
            try:
                code = proc.wait(timeout=_TIMEOUT)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                proc.wait()
                raise _Reject("原页渲染超时，请拆分文件或导出为带文字的 PDF。") from None
            if code == 2 and (work / "error").is_file():
                raise _Reject((work / "error").read_text(encoding="utf-8"))
            if code:
                raise _Reject("无法安全渲染材料，请检查格式、页数和本机渲染依赖。")
            pages = json.loads((work / "pages.json").read_text(encoding="utf-8"))
            if not 1 <= len(pages) <= page_limit:
                raise _Reject("无法对应原页。")
            images = [(work / f"{n}.png").read_bytes() for n in range(1, len(pages) + 1)]
            return dict(title=title.strip()[:150], pages=pages, images=images)
    except _Reject:
        raise
    except (OSError, ValueError, subprocess.SubprocessError):
        raise ValueError("本机原页渲染失败，请检查渲染环境。") from None
    finally:
        _SLOT.release()


def _restrict():
    """Bound child resources and disallow non-UNIX sockets before importing parsers."""
    import resource
    import socket
    for kind, limit in [(resource.RLIMIT_AS, 4096 * MIB), (resource.RLIMIT_CPU, 75),
                        (resource.RLIMIT_FSIZE, 128 * MIB), (resource.RLIMIT_CORE, 0),
                        (resource.RLIMIT_NOFILE, 512)]:
        _, hard = resource.getrlimit(kind)
        cap = limit if hard == resource.RLIM_INFINITY else min(limit, hard)
        resource.setrlimit(kind, (cap, cap))

    class Compare(ctypes.Structure):
        _fields_ = [("arg", ctypes.c_uint), ("op", ctypes.c_int),
                    ("a", ctypes.c_uint64), ("b", ctypes.c_uint64)]

    try:
        lib = ctypes.CDLL("libseccomp.so.2")
    except OSError:
        raise _Reject("本机缺少 Linux libseccomp2，已停止导入。") from None
    lib.seccomp_init.restype = ctypes.c_void_p
    ctx = ctypes.c_void_p(lib.seccomp_init(0x7fff0000))  # SCMP_ACT_ALLOW
    if not ctx:
        raise _Reject("无法初始化本地隔离，请检查 libseccomp。")
    try:
        cond = Compare(0, 1, socket.AF_UNIX, 0)  # SCMP_CMP_NE, socket(domain,...)
        call = lib.seccomp_syscall_resolve_name(b"socket")
        if (call < 0 or lib.seccomp_rule_add_array(ctx, 0x00050000 | errno.EPERM,
                                                 call, 1, ctypes.byref(cond)) or
                lib.seccomp_load(ctx)):
            raise _Reject("未能关闭渲染进程外部网络，已停止导入。")
    finally:
        lib.seccomp_release(ctx)


def _presentation(src, visible):
    """Apply tighter candidate limits before the existing slide-order and geometry pass."""
    data = src.read_bytes()
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        entries = archive.infolist()
        if len(entries) > 2400 or sum(x.file_size for x in entries) > 128 * MIB:
            raise _Reject("文稿解压后过大，请拆分后导入。")
        seen = set()
        for item in entries:
            name = item.filename.casefold()
            if (name in seen or name.startswith("/") or "\\" in name or ":" in name or
                    ".." in name.split("/") or len(name) > 512 or item.flag_bits & 1 or
                    item.file_size > 32 * MIB or item.compress_type not in (0, 8)):
                raise _Reject("无法安全读取文稿结构，请另存为标准未加密 PPTX。")
            seen.add(name)
            if re.fullmatch(r"ppt/printersettings/printersettings[0-9]+[.]bin", name):
                continue  # Dropped during visible.sanitize, never interpreted by Impress.
            if re.search(r"vbaproject|\.bin$|/(?:activex|macros|embeddings)/", name):
                raise _Reject("文稿包含宏、控件或嵌入文件，请先导出 PDF。")
            if not name.endswith((".xml", ".rels", ".svg")):
                continue
            if item.file_size > 12 * MIB:
                raise _Reject("单页过于复杂，请先导出 PDF。")
            raw = archive.read(item)
            if (b"\0" in raw or re.search(br"<!DOCTYPE|<!ENTITY|macroEnabled|vbaProject", raw, re.I)):
                raise _Reject("文稿包含不支持的活动内容，请先导出 PDF。")
            if name.endswith(".rels"):
                for rel in visible.readxml(raw):
                    target = rel.get("Target", "").strip()
                    if (rel.get("TargetMode", "").lower() == "external" or
                            re.search(r"^[a-zA-Z][\w+.-]*:|^//|\\", target)):
                        raise _Reject("文稿含外部链接，请移除链接或导出 PDF。")
            if name.endswith(".svg"):
                for node in visible.readxml(raw).iter():
                    if any(key.endswith("href") and not value.startswith("#")
                           for key, value in node.attrib.items()):
                        raise _Reject("请将带引用的矢量图转为图片，或导出 PDF。")
                if re.search(br"<script|@import|url\(\s*[^#]", raw, re.I):
                    raise _Reject("矢量图含活动内容，请先导出 PDF。")
    safe, sources = visible.sanitize(data, src.parent)
    if len(sources) > MAX_PAGES:
        raise _Reject(f"请将材料拆分为不超过 {MAX_PAGES} 页的文件。")
    if any(report.get("slide") for _, report, _ in sources):
        raise _Reject("文稿含隐藏页。为保留页码对应，请删除隐藏页或导出 PDF。")
    try:
        return visible.convert(safe), sources
    except FileNotFoundError:
        raise _Reject("本机未安装 LibreOffice Impress，可先在本地另存为 PDF。") from None
    except (ValueError, subprocess.SubprocessError):
        raise _Reject("PPTX 未能转为原页，请先在本地另存为 PDF。") from None


def _drawn_lines(page, original, position, scale, visible, original_pdf):
    """Keep complete lines whose glyphs actually contribute ink to this rendering.

    Render a second time without the text objects. Overlapping objects use
    separate passes so a different glyph behind a cover cannot supply evidence.
    Reject a whole suspect line instead of deleting just a minus sign or 不.
    """
    from PIL import ImageChops
    import pypdfium2.raw as raw

    tokens, objects, boxes = [], {}, {}
    text = page.get_textpage()
    try:
        if text.count_chars() > 18000:
            raise _Reject("单页文字过密，请将材料拆分。")
        for i in range(text.count_chars()):
            code = raw.FPDFText_GetUnicode(text, i)
            char = chr(code) if 0 < code < 0x110000 and not 0xd800 <= code <= 0xdfff else "\ufffd"
            if char.isspace():
                tokens.append((char, None))
                continue
            obj = raw.FPDFText_GetTextObject(text, i)
            if (not obj or char == "\ufffd" or not char.isprintable() or
                    raw.FPDFTextObj_GetTextRenderMode(obj) in (-1, 3, 7)):
                tokens.append(("\0", None))
                continue
            x1, y1, x2, y2 = text.get_charbox(i)
            a, b = position.to_bitmap(x1, y1)
            c, d = position.to_bitmap(x2, y2)
            l, r = sorted((a, c))
            t, b = sorted((b, d))
            r, b = max(r, l + 1), max(b, t + 1)
            if not (0 <= l < r <= original.width and 0 <= t < b <= original.height):
                tokens.append(("\0", None))
                continue
            key = ctypes.cast(obj, ctypes.c_void_p).value
            if key not in objects:
                active = ctypes.c_int()
                if not raw.FPDFPageObj_GetIsActive(obj, ctypes.byref(active)) or not active.value:
                    tokens.append(("\0", None))
                    continue
                objects[key] = obj
            boxes.setdefault(key, []).append((len(tokens), (l, t, r, b)))
            tokens.append((char, key))
    finally:
        text.close()

    if len(objects) > 1800:
        raise _Reject("页面图文层过多，请简化后重试。")
    layers = []
    for key, glyphs in boxes.items():
        xs, ys, xe, ye = zip(*(box for _, box in glyphs))
        l, t, r, b = min(xs), min(ys), max(xe), max(ye)
        for layer in layers:
            if all(c <= l or a >= r or d <= t or y >= b for a, y, c, d in layer.values()):
                break
        else:
            if len(layers) >= 8:
                continue  # Doubtful overlapping text remains unverified.
            layer = {}
            layers.append(layer)
        layer[key] = (l, t, r, b)
    verified = set()
    for layer in layers:
        try:
            if not all(raw.FPDFPageObj_SetIsActive(objects[k], False) for k in layer):
                continue
            ref = visible.rendered(page, scale)
        finally:
            for key in layer:
                raw.FPDFPageObj_SetIsActive(objects[key], True)
        diff = ImageChops.difference(original, ref)
        for key in layer:
            for i, box in boxes[key]:
                if max(hi for _, hi in diff.crop(box).getextrema()) >= 12:
                    verified.add(i)
    value = "".join(char if key is None or i in verified else "\0"
                    for i, (char, key) in enumerate(tokens))
    if not original_pdf:
        return [visible.clean(line) for line in value.splitlines() if "\0" not in line and line.strip()]

    # PDF rows need not be sentences. Do not detach a condition at a comma
    # when the line below is aligned and adjacent. Never bridge a suspect row.
    glyphs = {i: box for items in boxes.values() for i, box in items}
    lines, previous = [], None
    for match in re.finditer(r"[^\r\n]+", value):
        line = visible.clean(match[0])
        ink = [glyphs[i] for i in range(*match.span()) if i in verified]
        if not ink or "\0" in line:
            previous = None
            continue
        xs, ys, _, bottoms = zip(*ink)
        left, top, bottom = min(xs), min(ys), max(bottoms)
        if previous is not None and lines[-1].endswith(("，", ",", "、")):
            x, y, height = previous
            if abs(left - x) <= 2 * height and 0 <= top - y <= height:
                joiner = " " if lines[-1].endswith(",") else ""
                lines[-1] += joiner + line
            else:
                lines.append(line)
        else:
            lines.append(line)
        previous = left, bottom, bottom - top
    return lines


def _run(ext):
    _restrict()
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from v6.engine import visible
    import pypdfium2 as pdf

    src = Path.cwd() / ("input." + ext)
    sources = None
    if ext == "pptx":
        src, sources = _presentation(src, visible)
    try:
        doc = pdf.PdfDocument(src)
    except pdf.PdfiumError:
        raise _Reject("无法读取 PDF，请先解除加密或重新导出。") from None
    pages, size = [], 0
    with doc:
        if not 1 <= len(doc) <= MAX_PAGES:
            raise _Reject(f"支持 1 至 {MAX_PAGES} 页，请拆分材料。")
        if sources is not None and len(sources) != len(doc):
            raise _Reject("原文和渲染页码不一致，请导出 PDF。")
        if doc.count_attachments():
            raise _Reject("PDF 含附件，请移除后重试。")
        for i in range(len(doc)):
            page = doc[i]
            try:
                w, h = page.get_size()
                if not all(math.isfinite(k) and 20 <= k <= 14400 for k in (w, h)):
                    raise _Reject("原页尺寸异常，请重新导出。")
                scale = min(1480 / w, 1400 / h, 4)
                bmp = page.render(scale=scale)
                try:
                    pos = bmp.get_posconv(page)
                    image = bmp.to_pil().convert("RGB").copy()
                finally:
                    bmp.close()
                lines = _drawn_lines(page, image, pos, scale, visible, sources is None)
                if sources is not None:
                    # Preserve original paragraphs, signs, conditionals and punctuation.
                    proof = "".join("".join(s.split()) for s in lines)
                    lines = [s for s in sources[i][0] if "".join(s.split()) in proof]
                elif lines and lines[-1] == str(i + 1):
                    lines.pop()
                text = "\n".join(lines)
                if len(text) > 9000:
                    raise _Reject("单页有效文字超过 9000 字，请先拆分。")
                pages.append(dict(p=i + 1, title=lines[0][:150] if text else f"第 {i + 1} 页",
                                  text=text, kind="text" if text else "none", tables=[]))
                target = Path(f"{i + 1}.png")
                image.save(target, "PNG", compress_level=3)
                size += target.stat().st_size
                if size > MAX_PNG:
                    raise _Reject("原页图像超过 48 MiB，请将材料分册。")
            finally:
                page.close()
    if not any(visible.norm(p["text"]) for p in pages):
        raise _Reject("未找到可核对的可见文字。扫描件请先转换为带可选文字的文稿。")
    Path("pages.json").write_text(json.dumps(pages, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    try:
        if len(sys.argv) == 3:
            MAX_PAGES = min(180, max(1, int(sys.argv[2])))
        _run(sys.argv[1])
    except _Reject as error:
        Path("error").write_text(str(error), encoding="utf-8")
        sys.exit(2)
