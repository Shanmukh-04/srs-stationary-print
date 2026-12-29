import base64
import unittest

import agent
from tests.helpers import make_pdf, texts


def order(sides, pages=3, copies=1):
    return {"number": 7, "name": "Ravi <b>", "files": [
        {"name": "n.pdf", "data": base64.b64encode(make_pdf(pages)).decode(),
         "copies": copies, "sides": sides, "binding": "staple"}]}


class AgentTests(unittest.TestCase):
    def run_order(self, o):
        printed, flips = [], []
        agent.print_order(o, lambda pdf: printed.append(texts(pdf)), lambda: flips.append(1))
        return printed, flips

    def test_one_sided_slip_then_copies(self):
        printed, flips = self.run_order(order("one", copies=2))
        self.assertIn("Order #7", printed[0][0])
        self.assertNotIn("Collect", printed[0][0])
        self.assertEqual(printed[1], ["page 1", "page 2", "page 3"] * 2)
        self.assertEqual(flips, [])

    def test_two_sided_asks_to_turn_once(self):
        printed, flips = self.run_order(order("two"))
        self.assertEqual(printed[1:], [["page 1", "page 3"], ["page 2", ""]])
        self.assertEqual(flips, [1])

    def test_single_page_two_sided_needs_no_turn(self):
        printed, flips = self.run_order(order("two", pages=1))
        self.assertEqual((printed[1], flips), (["page 1"], []))

    def test_over_limit_prints_nothing(self):
        printed = []
        with self.assertRaises(ValueError):
            agent.print_order(order("one", pages=30, copies=2), printed.append, lambda: None)
        self.assertEqual(printed, [])
