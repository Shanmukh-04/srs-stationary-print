import unittest

import core
from tests.helpers import make_pdf, texts


class CoreTests(unittest.TestCase):
    def test_counts_pdf_pages(self):
        self.assertEqual(core.count_pages("a.PDF", make_pdf(5)), 5)

    def test_word_page_count_is_unknown(self):
        self.assertIsNone(core.count_pages("a.docx", b"PK\x03\x04rest"))

    def test_refuses_renamed_broken_and_unsupported_files(self):
        for name, data in [("a.pdf", b"hello"), ("a.pdf", b"%PDF-broken"),
                           ("a.jpg", make_pdf()), ("a.docx", b"hello"), ("a.exe", b"MZ")]:
            with self.subTest(name=name, data=data[:8]):
                self.assertRaises(ValueError, core.count_pages, name, data)

    def test_split_odd_pages_adds_blank_back(self):
        fronts, backs = core.split_duplex(make_pdf(3), 1, False)
        self.assertEqual(texts(fronts), ["page 1", "page 3"])
        self.assertEqual(texts(backs), ["page 2", ""])

    def test_split_copies_and_reverse(self):
        fronts, backs = core.split_duplex(make_pdf(2), 2, True)
        self.assertEqual(texts(fronts), ["page 1", "page 1"])
        self.assertEqual(texts(backs), ["page 2", "page 2"])
        _, backs = core.split_duplex(make_pdf(4), 1, True)
        self.assertEqual(texts(backs), ["page 4", "page 2"])
