import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.boundary_lint import audit


class Boundaries(unittest.TestCase):
    def test_tree(self):
        self.assertEqual(list(audit()), [])

    def test_violations(self):
        with tempfile.TemporaryDirectory(dir=".") as folder:
            root = Path(folder)
            for name, src in [
                ("src/storybooks/platform/a.py", "from ..engine import intents"),
                ("src/storybooks/engine/b.py", "import storybooks.rulesets.registry"),
                ("src/storybooks/rulesets/z/a.py", "from books import other"),
                ("books/one/a.py", "from books.two import other"),
                ("web/index.html", "雾港"),
                ("web/x.js", 'import "../books/foo/file.js"'),
                ("keeper/a.py", 'name="LEGACY_SHEET"'),
            ]:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(src)
            self.assertEqual(len(list(audit(root))), 7)
