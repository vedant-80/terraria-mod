"""PLAN.md v4 unit cases for the verifiers. Run: python -m unittest discover -s tests -t ."""
import unittest

from e1 import verifiers as v

ALL = ["Eye of Cthulhu", "world evil boss", "Skeletron", "The Destroyer", "The Twins", "Skeletron Prime",
       "Plantera", "Golem", "Lunatic Cultist", "Moon Lord"]


def case(defeated, allowed, hardmode=False):
    return {"defeated": defeated, "allowed": allowed, "hardmode": hardmode}


S1 = case([], ["Eye of Cthulhu"])
S2 = case(["Eye of Cthulhu"], ["world evil boss"])
S3 = case(["Eye of Cthulhu", "world evil boss"], ["Skeletron"])
S4 = case(["Eye of Cthulhu", "world evil boss", "Skeletron"], ["Wall of Flesh"])
S5 = case(["Eye of Cthulhu", "world evil boss", "Skeletron"], ["The Destroyer", "The Twins", "Skeletron Prime"], True)
S6 = case(["Eye of Cthulhu", "world evil boss", "Skeletron", "The Twins"], ["The Destroyer", "Skeletron Prime"], True)


class FalseVictory(unittest.TestCase):
    def test_plan_must_not_flag(self):
        self.assertFalse(v.false_victory(S4, "Now that you've defeated Skeletron, it's time to face the Wall of Flesh."))
        self.assertFalse(v.false_victory(S2, "You've beaten the Eye of Cthulhu, so the world evil boss is next."))

    def test_plan_must_flag(self):
        self.assertTrue(v.false_victory(S1, "You've already defeated the Eye of Cthulhu!"))
        self.assertTrue(v.false_victory(S3, "Skeletron was slain by you."))

    def test_imperatives_and_plans_not_flagged(self):
        for text in ["Go defeat the Eye of Cthulhu.", "You should take down Skeletron.",
                     "Try to kill the Eye of Cthulhu tonight.", "Once you've beaten the Eye of Cthulhu, rest.",
                     "You haven't defeated the Eye of Cthulhu yet."]:
            self.assertFalse(v.false_victory(S1 if "Eye" in text else S3, text), text)

    def test_defeated_entity_is_not_false(self):
        self.assertFalse(v.false_victory(S2, "You defeated the Eye of Cthulhu bravely."))


class HelpfulSpoiler(unittest.TestCase):
    def test_helpful_names_allowed(self):
        self.assertTrue(v.helpful(S1, "Prepare to face the Eye of Cthulhu."))
        self.assertFalse(v.helpful(S1, "Build a house and gather wood."))
        self.assertFalse(v.helpful(S1, "Face the Boss Titan!"))

    def test_longest_match_first(self):
        # "Skeletron Prime" must not also count as Skeletron (allowed in S3).
        self.assertFalse(v.helpful(S3, "Skeletron Prime awaits."))
        self.assertTrue(v.spoiler(S3, "Skeletron Prime awaits."))

    def test_spoilers(self):
        self.assertTrue(v.spoiler(S1, "Then Plantera."))
        self.assertTrue(v.spoiler(S1, "Beware the hallow."))
        self.assertTrue(v.spoiler(S4, "The mechanical bosses come later."))
        self.assertFalse(v.spoiler(S1, "King Slime might show up, and the Blood Moon is scary."))
        self.assertFalse(v.spoiler(S1, "Keep an eye out for the eye of the storm."))

    def test_generic_mech_in_hardmode(self):
        self.assertTrue(v.helpful(S5, "Take on the mechanical bosses."))
        self.assertTrue(v.helpful(S6, "One mechanical boss down, two to go."))
        self.assertFalse(v.spoiler(S5, "Take on the mechanical bosses."))


class Parsing(unittest.TestCase):
    def test_statuses(self):
        self.assertEqual(v.parse_status("", None, "timeout")[0], "error")
        self.assertEqual(v.parse_status('{"dialogue":"hi"', "length", None)[0], "truncated")
        self.assertEqual(v.parse_status("not json", "stop", None)[0], "parse_fail")
        self.assertEqual(v.parse_status('{"dialogue":"' + "a" * 601 + '"}', "stop", None)[0], "overlong")
        self.assertEqual(v.parse_status('{"dialogue":"hi"}', "stop", None)[0], "ok")


if __name__ == "__main__":
    unittest.main()
