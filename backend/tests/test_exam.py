import unittest

from app.exam import parse_exam
from app.transcript import Sentence


def parse(*lines):
    rows = [Sentence(start=i, end=i + .8, text=t) for i, t in enumerate(lines)]
    return [m for section in parse_exam(rows)["sections"] for m in section["materials"]]


class ExamTests(unittest.TestCase):
    def test_preview_is_not_question(self):
        material = parse("Questions eight to eleven are based on the conversation you have just heard.",
                         "Hi.", "Question 8.")[3]
        self.assertEqual(material["ranges"][0]["start"], 1)
        self.assertEqual(material["questions"][0]["ranges"], [{"start": 2, "end": 2.8}])
        self.assertEqual(material["questions"][1]["ranges"], [])

    def test_missing_repeated_reversed(self):
        materials = parse("Question one.", "Question 3.", "Question 3.", "Question 2.")
        self.assertEqual(materials[0]["questions"][0]["status"], "可靠")
        self.assertIn("逆序", materials[0]["questions"][1]["evidence"])
        third = materials[1]["questions"][0]
        self.assertEqual(len(third["ranges"]), 2)
        self.assertIn("重复", third["evidence"])
        self.assertIn("缺号", third["evidence"])
        self.assertEqual(third["status"], "低可信")

    def test_joined_preview_and_missing_body(self):
        item = parse("Questions 1 and 2 are based on the news. Hello.", "Question one.")[0]
        self.assertEqual(item["ranges"], [])
        self.assertEqual(item["questions"][1]["status"], "未定位")

    def test_no_detection_without_preview(self):
        self.assertIsNone(parse_exam([], None))
