from unittest import TestCase
from core import listing, duplicates
from sources.fincaraiz import amenities
from report import chart, comparison
import re


class South(TestCase):
    def test_city_priority_and_duplicate_boundaries(self):
        rows = [listing(city, "1", "https://example.org/"+city, "Centro", 55,
                        1800000, "", miss=0, city=city, bedrooms=2, bathrooms=2)
                for city in ["Caldas", "Sabaneta"]]
        duplicates(rows)
        self.assertTrue(all(r["group"] == "C" and not r["duplicate"] for r in rows))
        self.assertIn("Caldas", comparison(rows))

    def test_amenities(self):
        a = amenities({"facilities": [{"name":"Piscina"}]}, "sin ascensor")
        self.assertEqual(a["pool"], "Yes")
        self.assertEqual(a["elevator"], "No")
        self.assertIsNone(a["gym"])

    def test_tail_and_empty(self):
        prices = [1200000]*20 + [60000000]
        html = chart([dict(rent=p) for p in prices], "#123456")
        self.assertEqual(sum(map(int, re.findall(r'align="center">(\d+)<br>', html))), 21)
        self.assertIn("No verified", chart([], "#123456"))
