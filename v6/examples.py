"""Build anonymous PowerPoint decks from reviewed constants. No slide files in git."""
from datetime import datetime
from functools import lru_cache
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo
import re

from lxml import etree
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Pt

from .synthetic import SHARING, PROCUREMENT


def color(value):
    return RGBColor.from_string(value)


def fill(obj, hexcode):
    obj.fill.solid()
    obj.fill.fore_color.rgb = color(hexcode)


def text(frame, content, size, shade, bold, right=False, pad=0):
    frame.margin_left = frame.margin_right = Pt(pad)
    frame.margin_top = frame.margin_bottom = Pt(0)
    frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    frame.word_wrap = True
    frame.auto_size = None
    para = frame.paragraphs[0]
    para.alignment = PP_ALIGN.RIGHT if right else PP_ALIGN.LEFT
    para.space_after = Pt(0)
    para.space_before = Pt(0)
    para.line_spacing = 1.05
    run = para.add_run()
    run.text = content
    run.font.name = "Noto Sans CJK SC"
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color(shade)


def table(slide, rect, widths, rows):
    tbl = slide.shapes.add_table(len(rows), len(widths), *rect).table
    for j, width in enumerate(widths):
        tbl.columns[j].width = Pt(width)
    for i, row in enumerate(rows):
        tbl.rows[i].height = int(rect[-1] / len(rows))
        for j, value in enumerate(row):
            cell = tbl.cell(i, j)
            cell.margin_left = cell.margin_right = Pt(8)
            cell.margin_top = cell.margin_bottom = Pt(1)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            fill(cell, "143E37" if not i else ("EEF5F1" if i % 2 else "F8FAF9"))
            text(cell.text_frame, value, 15.5, "FFFFFF" if not i else "143D38", not i or not j)


def chart(slide, rect, categories, values):
    series = CategoryChartData()
    series.categories = categories
    series.add_series("测算示例", values)
    graph = slide.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, *rect, series).chart
    graph.has_legend = False
    graph.font.name = "Noto Sans CJK SC"
    graph.font.size = Pt(13)
    graph.plots[0].has_data_labels = True
    fill(graph.series[0].format, "187160")


def cover(slide):
    fill(slide.background, "0D3832")
    for i in range(12):
        ring = slide.shapes.add_shape(MSO_SHAPE.OVAL, Pt(580 + 13*i), Pt(85 + 8*i),
                                      Pt(362 - 22*i), Pt(362 - 22*i))
        ring.fill.background()
        ring.line.color.rgb = color("E4B777" if i in (2, 7) else "2C7066")
        ring.line.width = Pt(1.2)


def normalize(blob):
    """Deterministic timestamps in the presentation and its chart data workbooks."""
    dest = BytesIO()
    with ZipFile(BytesIO(blob)) as source, ZipFile(dest, "w") as output:
        for name in sorted(source.namelist()):
            # Discard printer settings and the template thumbnail, including links to them.
            if name.startswith(("ppt/printerSettings/", "docProps/thumbnail.")):
                continue
            raw = source.read(name)
            if name.endswith(".rels") or name == "[Content_Types].xml":
                root = etree.fromstring(raw)
                for part in list(root):
                    if (part.get("Type", "").endswith(("/printerSettings", "/thumbnail"))
                            or part.get("Extension") in ("bin", "jpeg")):
                        root.remove(part)
                raw = etree.tostring(root, encoding="UTF-8", xml_declaration=True)
            if name.endswith(".xlsx"):
                raw = normalize(raw)
            if name == "docProps/core.xml":
                raw = re.sub(rb"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", b"2000-01-01T00:00:00Z", raw)
            output.writestr(ZipInfo(name), raw, compress_type=ZIP_DEFLATED)
    return dest.getvalue()


@lru_cache(maxsize=2)
def build(case="sharing"):
    content = {"sharing": SHARING, "procurement": PROCUREMENT}[case]
    deck = Presentation()
    deck.slide_width, deck.slide_height = Pt(960), Pt(540)
    meta = deck.core_properties
    meta.author = meta.last_modified_by = "CONTRA"
    meta.title = "虚构案例"
    meta.comments = ""
    meta.modified = meta.created = datetime(2000, 1, 1)
    for index, page in enumerate(content):
        slide = deck.slides.add_slide(deck.slide_layouts[6])
        if case == "sharing" and index == 0:
            cover(slide)
        for kind, coords, *args in page:
            rect = tuple(Pt(x) for x in coords)
            if kind == "text":
                item = slide.shapes.add_textbox(*rect)
                text(item.text_frame, *args)
            elif kind == "table":
                table(slide, rect, *args)
            elif kind == "chart":
                chart(slide, rect, *args)
            else:
                raise ValueError("Unknown example part")
    buf = BytesIO()
    deck.save(buf)
    return normalize(buf.getvalue())
