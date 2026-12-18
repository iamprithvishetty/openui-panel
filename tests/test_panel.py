import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PIL import Image

from panel.fb import Geometry, cell_metrics, read_geometry, to_image, to_rgb565
from panel.responder import answer_for
from openui_tui.library import load_library
from openui_tui.parser import parse
from openui_tui.render import Renderer

LIB = ROOT / "library" / "panel.json"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"


class FramebufferTests(unittest.TestCase):
    def test_missing_device_falls_back_to_800x480(self):
        g = read_geometry("/nonexistent/fb9")
        self.assertEqual((g.width, g.height, g.bpp), (800, 480, 16))

    def test_rgb565_packing_is_two_bytes_per_pixel(self):
        img = Image.new("RGB", (4, 2), (255, 0, 0))
        data = to_rgb565(img)
        self.assertEqual(len(data), 4 * 2 * 2)
        self.assertEqual(data[:2], b"\x00\xf8")  # pure red in RGB565, little endian

    def test_cell_metrics_fit_the_panel(self):
        cw, ch = cell_metrics(Geometry(800, 480), 60, 22)
        self.assertEqual(cw * 60 <= 800, True)
        self.assertEqual(ch * 22 <= 480, True)

    def test_canvas_becomes_an_image_of_panel_size(self):
        lib = load_library(LIB)
        canvas = Renderer(lib).render(parse('root = Header("hello")'), 60)
        img = to_image(canvas, Geometry(800, 480), FONT, 60, 22)
        self.assertEqual(img.size, (800, 480))


class ResponderTests(unittest.TestCase):
    def test_each_answer_is_valid_openui_lang(self):
        for question in ("usb will not enumerate", "brownout on transmit", "sensor reads zero"):
            doc = parse(answer_for(question))
            self.assertEqual(doc.errors, [], question)
            self.assertEqual(doc.unresolved, [], question)

    def test_unknown_question_still_answers(self):
        self.assertTrue(answer_for("something nobody wrote about").startswith("root ="))


class LibraryTests(unittest.TestCase):
    def test_panel_library_loads(self):
        lib = load_library(LIB)
        self.assertIn("Screen", lib.components)
        self.assertIn("Callout", lib.components)


if __name__ == "__main__":
    unittest.main()


class PromptTests(unittest.TestCase):
    def test_prompt_names_the_panel_size_and_the_components(self):
        from panel.app import system_prompt
        lib = load_library(LIB)
        prompt = system_prompt(lib, 44, 26)
        self.assertIn("44 columns by 26 rows", prompt)
        for name in ("Screen", "Header", "Callout", "Table", "Bullets"):
            self.assertIn(name, prompt)
