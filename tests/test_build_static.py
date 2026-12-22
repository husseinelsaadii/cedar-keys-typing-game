import json
import tempfile
import unittest
from pathlib import Path

from cedar_keys import __version__
from cedar_keys.build_static import MARKER, build, game_data
from cedar_keys.game import LEVEL_KEYS, RANKS


class BuildStaticTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out = Path(self.tmp.name) / "site"

    def test_game_data_matches_python_rules(self):
        data = game_data()
        self.assertEqual(data["version"], __version__)
        self.assertEqual([lvl["key"] for lvl in data["levels"]], list(LEVEL_KEYS))
        self.assertEqual(len(data["passages"]), 100)
        self.assertEqual([r["title"] for r in data["ranks"]], [r.title for r in RANKS])
        self.assertEqual(data["limits"]["chars_per_word"], 5)

    def test_build_writes_a_playable_site(self):
        build(self.out)
        for name in [
            "index.html",
            ".nojekyll",
            MARKER,
            "static/app.js",
            "static/browser-backend.js",
            "static/style.css",
            "static/game-data.json",
            "static/favicon.svg",
            "static/fonts/reem-kufi-latin.woff2",
            "static/fonts/OFL-ReemKufi.txt",
        ]:
            with self.subTest(file=name):
                self.assertTrue((self.out / name).is_file())
        self.assertFalse((self.out / "static" / "index.html").exists())

        page = (self.out / "index.html").read_text(encoding="utf-8")
        self.assertLess(page.index("static/browser-backend.js"), page.index("static/app.js"))
        self.assertIn("Content-Security-Policy", page)
        self.assertNotIn('="/static/', page)  # paths must be relative to work under /repo-name/

        data = json.loads((self.out / "static" / "game-data.json").read_text(encoding="utf-8"))
        self.assertEqual(len(data["passages"]), 100)

    def test_rebuild_replaces_its_own_output(self):
        build(self.out)
        (self.out / "old-file.txt").write_text("stale")
        build(self.out)
        self.assertFalse((self.out / "old-file.txt").exists())

    def test_refuses_to_overwrite_an_unrelated_folder(self):
        self.out.mkdir()
        (self.out / "important.txt").write_text("keep me")
        with self.assertRaises(FileExistsError):
            build(self.out)
        self.assertTrue((self.out / "important.txt").exists())


if __name__ == "__main__":
    unittest.main()
