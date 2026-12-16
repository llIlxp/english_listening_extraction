import unittest

from app.asr.base import Segment, Word
from app.transcript import split_sentences


class SentenceTests(unittest.TestCase):
    def test_word_boundaries_and_gap(self):
        words = [Word(start=i, end=i + .4, text=text)
                 for i, text in enumerate([" Dr.", " Li?", " Yes!"])]
        rows = split_sentences(Segment(start=0, end=3, text="Dr. Li? Yes!", words=words))
        self.assertEqual([(r.text, r.start, r.end) for r in rows],
                         [("Dr. Li?", 0, 1.4), ("Yes!", 2, 2.4)])

    def test_zero_length_tail_does_not_disable_earlier_sentence(self):
        rows = split_sentences(Segment(start=0, end=2, text="Yes. And", words=[
            Word(start=0, end=1, text="Yes."), Word(start=2, end=2, text=" And")]))
        self.assertEqual([row.coarse for row in rows], [False, True])

    def test_incomplete_words_keep_full_segment(self):
        row, = split_sentences(Segment(start=2, end=8, text="One. Two.",
                                       words=[Word(start=2, end=3, text="One.")]))
        self.assertTrue(row.coarse)
        self.assertEqual((row.text, row.end), ("One. Two.", 8))
