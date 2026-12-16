import unittest

from storybooks.platform.ports import Error
from storybooks.rulesets.registry import discover


class Systems(unittest.TestCase):
    def setUp(self):
        self.registry = discover()
        self.sheet = dict(name="甲", hp=9, san=30, mp=8, luck=50, skills={"写作": 60})

    def system(self, name):
        return self.registry[name, "1.0.0"].system

    def test_empty(self):
        free = self.system("narrative_freeform")
        self.assertEqual(free.display(free.validate(dict(name="纸")))["tracks"], [])
        with self.assertRaises(Error):
            free.resolve({}, {})
        with self.assertRaises(Error):
            free.apply({}, dict(hp=1))

    def test_percentile(self):
        rules = self.system("coc7_d100")
        sheet = rules.validate(self.sheet)
        self.assertEqual(
            [rules.grade(n, 60) for n in (1, 12, 30, 60, 61, 100)],
            ["critical", "extreme", "hard", "regular", "failure", "fumble"],
        )
        self.assertEqual(rules.grade(96, 49), "fumble")
        for mode, value in [("bonus", 30), ("penalty", 100)]:
            card, _ = rules.resolve({"skill": "写作", mode: 1}, sheet, [0, 0, 3])
            self.assertEqual(card["result"], value)
            self.assertEqual(card["faces"], [0, 0, 3])
        with self.assertRaises(Error):
            rules.resolve({"skill": "写作", "threshold": 99}, sheet)

    def test_display_bounds(self):
        rules = self.system("coc7_d100")
        sheet = rules.validate(dict(self.sheet, max_hp=12, mp=0, max_mp=0))
        tracks = rules.display(sheet)["tracks"]
        self.assertEqual(tracks[0], dict(label="生命", value="9 / 12", current=9, max=12, ratio=0.75))
        self.assertEqual(tracks[2], dict(label="魔法", value="0 / 0"))

    def test_saves_and_conditions(self):
        rules = self.system("cairn_d100")
        sheet = rules.validate(self.sheet)
        self.assertEqual(
            rules.resolve({"skill": "写作"}, sheet, [60])[0]["tone"], "success"
        )
        self.assertEqual(
            rules.resolve({"skill": "写作"}, sheet, [61])[0]["tone"], "failure"
        )
        result, changes = rules.apply(sheet, dict(hp=-2, add=["疲惫"]))
        self.assertEqual(
            (result["hp"], result["conditions"], len(changes)), (7, ["疲惫"], 2)
        )
        self.assertEqual(sheet["hp"], 9)
        for patch in [dict(hp=-10), dict(unlisted=1), dict(mp=True)]:
            with self.assertRaises(Error):
                rules.apply(sheet, patch)
