import sys
import tempfile
import unittest
import xml.dom.minidom
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "report"))

from build_figures import build  # noqa: E402


class ReportFiguresTest(unittest.TestCase):
    def test_figures_are_valid_labelled_svg(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = build(str(ROOT / "examples/f2_cost_sensitivity_v1"), tmp)
            self.assertEqual(
                {p.name for p in paths}, {"costs_by_scenario.svg", "final_nav_by_scenario.svg"}
            )
            for p in paths:
                text = p.read_text(encoding="utf-8")
                xml.dom.minidom.parseString(text)
                self.assertIn("SYNTHETIC", text)
            self.assertIn("241.68", (Path(tmp) / "costs_by_scenario.svg").read_text())


if __name__ == "__main__":
    unittest.main()
