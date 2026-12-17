import ast
import tempfile
import unittest
from pathlib import Path

import localization as loc


class CatalogTests(unittest.TestCase):
    def test_all_messages(self):
        used = set()
        for file in ("access_cube.py", "cube.py", "voice.py", "ir.py"):
            for node in ast.walk(ast.parse(Path(file).read_text(encoding="utf-8-sig"))):
                if (
                    isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Name)
                    and node.func.id == "tr"
                ):
                    key = node.args[0].value
                    used.add(key)
                    fields = loc.fields(loc.DEFAULTS[key])
                    self.assertEqual(
                        {int(f[0]) for f in fields}, set(range(len(node.args) - 1)), key
                    )
        self.assertEqual(used, set(loc.DEFAULTS) - {"_name"})
        other = loc.read_catalog(Path("lang/id.json"))
        self.assertEqual(set(other), set(loc.DEFAULTS))
        self.assertEqual(loc.merge_catalog(loc.DEFAULTS, other), other)

    def test_partial_translation(self):
        base = {"a": "Field {0}", "b": "Saved", "c": "Test"}
        for broken in ("", "{x}", "{0.__class__}", "{0:100000}", "{", None):
            result = loc.merge_catalog(base, {"a": broken, "b": "Done"})
            self.assertEqual(result, {"a": "Field {0}", "b": "Done", "c": "Test"})

    def test_selection(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            (folder / "fr.json").write_text('{"_name":"Français","help":"Aide"}', encoding="utf8")
            (folder / "bad.json").write_text("{", encoding="utf8")
            options = loc.available(folder)
            self.assertEqual(options, {"en": "English", "fr": "Français"})
            path = folder / "language.txt"
            self.assertEqual(loc.selected(options, path), "en")
            loc.save("id", path)
            self.assertEqual(loc.selected(loc.LANGUAGES, path), "id")
            self.assertEqual(loc.selected(options, path), "en")
