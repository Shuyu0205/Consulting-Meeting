"""Local engineering tests for the handout import. No model or network needed."""
from io import BytesIO
import shutil
import unittest
import zipfile

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches
from v6.folios613 import render
from v6.schema import Page


def _pdf(*streams, extra=""):
    """Independent, small, uncompressed PDF fixtures with a standard font."""
    objects = ["<</Type/Catalog /Pages 2 0 R>>", "", "<</Type/Font /Subtype/Type1 /BaseFont/Helvetica>>"]
    refs = []
    for s in streams:
        n = len(objects) + 1
        refs.append(f"{n} 0 R")
        objects.append(f"<</Type/Page /Parent 2 0 R /MediaBox [0 0 500 300] "
                       f"/Resources <</Font <</F0 3 0 R>>>> /Contents {n+1} 0 R {extra}>>")
        objects.append(f"<</Length {len(s)}>>\nstream\n{s}\nendstream")
    objects[1] = f"<</Type/Pages /Kids [{' '.join(refs)}] /Count {len(refs)}>>"
    contents, offsets = "%PDF-1.4\n", ""
    for i, item in enumerate(objects, 1):
        offsets += f"{len(contents):010} 00000 n \n"
        contents += f"{i} 0 obj\n{item}\nendobj\n"
    count = len(objects) + 1
    return (contents + f"xref\n0 {count}\n0000000000 65535 f \n" + offsets +
            f"trailer\n<</Root 1 0 R /Size {count}>>\nstartxref\n{len(contents)}\n%%EOF\n").encode()


def _slide_file(hidden_page=False, sensitive=False):
    deck = Presentation()
    one = deck.slides.add_slide(deck.slide_layouts[6])
    two = deck.slides.add_slide(deck.slide_layouts[6])
    if hidden_page:
        two._element.set("show", "0")

    def write(page, msg, row, x=1):
        box = page.shapes.add_textbox(Inches(x), Inches(row), Inches(7), Inches(.5))
        box.text = msg
        return box

    write(one, "Baseline -12.5% if renewed.", 1)
    write(two, "Conditional alternative", 1)
    if sensitive:
        write(one, "Outside", 1, 20)
        hidden = write(one, "Hidden", 2)
        hidden._element.find("./*/{*}cNvPr").set("hidden", "1")
        write(one, "Veiled", 3)
        one.notes_slide.notes_text_frame.text = "SpeakerNotes"
    cover = one.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(.8), Inches(2.9), Inches(8), Inches(.8))
    cover.fill.solid()
    cover.fill.fore_color.rgb = RGBColor(255, 255, 255)
    cover.line.fill.background()
    out = BytesIO()
    deck.save(out)
    return out.getvalue()


def _zip(*pairs):
    out = BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        for name, data in pairs:
            archive.writestr(name, data)
    return out.getvalue()


class Handout(unittest.TestCase):
    def test_visible_pdf_only(self):
        first = """
BT /F0 14 Tf 32 260 Td (Baseline -12.5% if renewed.) Tj ET
BT /F0 14 Tf 32 220 Td 3 Tr (Hidden layer) Tj ET
BT /F0 14 Tf 32 180 Td 0 Tr (Covered by block) Tj ET
0 0 0 rg 0 158 440 45 re f
1 1 1 rg BT /F0 14 Tf 32 110 Td (Same as background) Tj ET
0 0 0 rg BT /F0 14 Tf 540 70 Td (Off canvas) Tj ET
"""
        doc = render("Test.PDF", _pdf(first, "1 0 0 rg 30 80 55 55 re f",
                                      "BT /F0 14 Tf 32 60 Td (Third page.) Tj ET"))
        self.assertEqual(doc["title"], "Test")
        self.assertEqual([Page.model_validate(p).p for p in doc["pages"]], [1, 2, 3])
        self.assertEqual([p["text"] for p in doc["pages"]], ["Baseline -12.5% if renewed.", "", "Third page."])
        self.assertEqual([p["kind"] for p in doc["pages"]], ["text", "none", "text"])
        for im in doc["images"]:
            with Image.open(BytesIO(im)) as page:
                self.assertEqual(page.format, "PNG")
                self.assertLessEqual(max(page.size), 1481)
        with Image.open(BytesIO(doc["images"][1])) as page:
            self.assertEqual(page.getpixel((150, 550)), (255, 0, 0))

    def test_wrapped_condition_is_not_a_separate_decision(self):
        stream = """
BT /F0 14 Tf 16 TL 32 240 Td (Only if demand changes,) Tj T* (withdraw the current proposal.) Tj ET
BT /F0 14 Tf 32 110 Td (Separate paragraph.) Tj ET
"""
        value = render("wrapped.pdf", _pdf(stream))["pages"][0]["text"]
        self.assertEqual(value.splitlines(), ["Only if demand changes, withdraw the current proposal.",
                                              "Separate paragraph."])

    def test_rotation_and_crop(self):
        stream = """
BT /F0 14 Tf 32 240 Td (Hidden by crop) Tj ET
BT /F0 14 Tf 32 120 Td (Rotated page) Tj ET
"""
        doc = render("crop.pdf", _pdf(stream, extra="/Rotate 90 /CropBox [20 20 430 180]"))
        self.assertEqual(doc["pages"][0]["text"], "Rotated page")

    def test_no_surviving_fragment_of_qualified_statement(self):
        stream = """
BT /F0 14 Tf 32 240 Td (Not approved.) Tj ET
1 1 1 rg 28 230 26 30 re f
0 0 0 rg BT /F0 14 Tf 32 120 Td (Feedback.) Tj ET
"""
        self.assertEqual(render("covered.pdf", _pdf(stream))["pages"][0]["text"], "Feedback.")

    def test_reject_nonvisible_scans_or_oversized_document(self):
        with self.assertRaisesRegex(ValueError, "可见文字"):
            render("scan.pdf", _pdf("BT /F0 14 Tf 32 220 Td 3 Tr (Hidden OCR) Tj ET"))
        with self.assertRaisesRegex(ValueError, "60"):
            render("too-long.pdf", _pdf(*[""] * 61))

    @unittest.skipUnless(shutil.which("soffice"), "requires LibreOffice Impress")
    def test_pptx_matches_rendering_excludes_hidden_off_canvas_and_notes(self):
        doc = render("Slides.pptx", _slide_file(sensitive=True))
        self.assertEqual([p["text"] for p in doc["pages"]],
                         ["Baseline -12.5% if renewed.", "Conditional alternative"])
        self.assertEqual(len(doc["images"]), 2)
        self.assertNotEqual(*doc["images"])
        self.assertTrue(doc["images"] == render("Clean.pptx", _slide_file())["images"])

    def test_reject_hidden_slides(self):
        with self.assertRaisesRegex(ValueError, "隐藏页"):
            render("hidden.pptx", _slide_file(hidden_page=True))

    def test_reject_unsafe_packages_before_conversion(self):
        for name, raw, reason in (
            ("../x", "", "文稿结构"),
            ("ppt/vbaProject.bin", "", "宏"),
            ("ppt/presentation.xml", "<!DOCTYPE test>", "活动"),
            ("ppt/a.rels", '<Relationships><Relationship Target="file:///x"/></Relationships>', "链接"),
            ("ppt/media/a.svg", '<svg><image href="https://invalid.invalid/"/></svg>', "矢量"),
        ):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, reason):
                render("file.pptx", _zip((name, raw)))

    def test_reject_empty_wrong_type_and_path(self):
        for name, raw in (("../x.pdf", b"%PDF-"), (r"C:\x.pdf", b"%PDF-"), ("id.ppt", b"PK"),
                          ("test.pptx", b"%PDF-"), (".pdf", b"%PDF-"), ("blank.pdf", b"")):
            with self.subTest(name=name), self.assertRaises(ValueError):
                render(name, raw)


if __name__ == "__main__":
    unittest.main()
