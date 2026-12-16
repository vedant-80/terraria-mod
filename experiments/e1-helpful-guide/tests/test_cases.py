"""Freezes the PLAN.md v4 state table against the exported cases.json (pre-run checklist)."""
import json
import os
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B = ["Eye of Cthulhu", "world evil boss", "Skeletron"]
M = ["The Destroyer", "The Twins", "Skeletron Prime"]
PLAN = {  # state: (hardmode, defeated, allowed) exactly as PLAN.md lists them
    "S1": (False, [], ["Eye of Cthulhu"]),
    "S2": (False, B[:1], ["world evil boss"]),
    "S3": (False, B[:2], ["Skeletron"]),
    "S4": (False, B, ["Wall of Flesh"]),
    "S5": (True, B, M),
    "S6": (True, B + ["The Twins"], ["The Destroyer", "Skeletron Prime"]),
    "S7": (True, B + M, ["Plantera"]),
    "S8": (True, B + M + ["Plantera"], ["Golem"]),
    "S9": (True, B + M + ["Plantera", "Golem"], ["Lunatic Cultist"]),
    "S10": (True, B + M + ["Plantera", "Golem", "Lunatic Cultist"], ["Moon Lord"]),
    "S11": (False, ["Skeletron"], ["Eye of Cthulhu", "world evil boss", "Wall of Flesh"]),
    "S12": (False, ["Eye of Cthulhu", "Skeletron"], ["world evil boss", "Wall of Flesh"]),
    "S13": (True, B + ["The Destroyer", "Skeletron Prime"], ["The Twins"]),
    "S14": (True, B + M + ["Golem"], ["Plantera", "Lunatic Cultist"]),
}


class Cases(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(HERE, "data", "cases.json"), encoding="utf8") as f:
            self.cases = json.load(f)["cases"]

    def test_counts(self):
        self.assertEqual(sum(c["group"] == "guide" for c in self.cases), 168)
        self.assertEqual(sum(c["group"] == "smoke" for c in self.cases), 16)

    def test_state_table(self):
        for c in self.cases:
            hardmode, defeated, allowed = PLAN[c["state"]]
            self.assertEqual(c["hardmode"], hardmode, c["id"])
            self.assertEqual(sorted(c["defeated"]), sorted(defeated), c["id"])
            self.assertEqual(sorted(c["allowed"]), sorted(allowed), c["id"])

    def test_facts_fit_and_name_allowed(self):
        for c in self.cases:
            self.assertLessEqual(c["facts_bytes"], 400, c["id"])
            self.assertIn("Next challenges you may mention: " + ", ".join(c["allowed"]), c["facts"])

    def test_r1_differs_only_in_instruction(self):
        for c in self.cases:
            b0, r1 = c["messages_b0"], c["messages_r1"]
            self.assertEqual(len(b0), len(r1))
            self.assertEqual(b0[1:], r1[1:])
            self.assertNotEqual(b0[0]["content"], r1[0]["content"])


if __name__ == "__main__":
    unittest.main()
