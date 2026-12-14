from __future__ import annotations

import re
import unittest
from pathlib import Path

from app import __version__
from app.genome_hub import GENOME_CATALOG
from app.primer_designer import RESTRICTION_ENZYMES

ROOT = Path(__file__).resolve().parents[1]


class ReleaseConsistencyTests(unittest.TestCase):
    def test_version_matches_metadata_and_assets(self) -> None:
        self.assertEqual(__version__, "1.3.5")

        pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertRegex(pyproject, r'version\s*=\s*"1\.3\.5"')

        citation = (ROOT / "CITATION.cff").read_text(encoding="utf-8")
        self.assertRegex(citation, r'version:\s*"1\.3\.5"')

        html = (ROOT / "app" / "static" / "index.html").read_text(encoding="utf-8")
        self.assertIn("styles.css?v=1.3.5", html)
        self.assertIn("guide.css?v=1.3.5", html)
        self.assertIn("app.js?v=1.3.5", html)
        self.assertNotIn("?v=1.3.2", html)
        self.assertNotIn("?v=1.3.3", html)
        self.assertNotIn("?v=1.3.4", html)

        app_js = (ROOT / "app" / "static" / "app.js").read_text(encoding="utf-8")
        self.assertIn("PhenoBSA v1.3.5", app_js)
        self.assertNotIn("PhenoBSA v1.3.2", app_js)
        self.assertNotIn("PhenoBSA v1.3.4", app_js)

    def test_readme_and_docs_accuracy(self) -> None:
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("1.3.5", readme)
        self.assertIn("32", readme)
        self.assertNotIn(">100 enzymes", readme)
        self.assertNotIn("Wet-Lab Marker Output", readme)
        self.assertNotIn("44.0 GB", readme)
        self.assertNotIn("44 GB", readme)

        quickstart = (ROOT / "README_QuickStart.txt").read_text(encoding="utf-8")
        self.assertIn("1.3.5", quickstart)
        self.assertNotIn("1.3.2", quickstart)
        self.assertNotIn("1.3.4", quickstart)

        zh_guide = (ROOT / "使用说明.txt").read_text(encoding="utf-8")
        self.assertIn("1.3.5", zh_guide)
        self.assertNotIn("1.3.2", zh_guide)
        self.assertNotIn("1.3.4", zh_guide)

        has_runtime = (ROOT / "runtime" / "python.exe").is_file()
        if not has_runtime:
            self.assertNotIn("Windows Portable", quickstart)
            self.assertNotIn("Windows Portable", zh_guide)
            self.assertNotIn("无需另装 Python", zh_guide)

    def test_launcher_and_catalog_bounds(self) -> None:
        debug_bat = (ROOT / "Launch_PhenoBSA_Debug.bat").read_text(encoding="utf-8")
        self.assertIn(r"runtime\python.exe", debug_bat)
        self.assertIn(r".venv\Scripts\python.exe", debug_bat)
        self.assertIn(r"scripts\bootstrap.ps1", debug_bat)
        self.assertTrue((ROOT / "scripts" / "bootstrap.ps1").is_file())

        self.assertEqual(len(RESTRICTION_ENZYMES), 32)
        self.assertEqual(len(GENOME_CATALOG), 23)


if __name__ == "__main__":
    unittest.main()
