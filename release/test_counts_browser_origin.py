from unittest import TestCase, main
from unittest.mock import patch

import counts_browser_origin as c


class CountsBrowserOrigin(TestCase):
    def test_fixed_anchors_are_scoped_and_reversible(self):
        before = ("\n/* gap */\n".join(a for a, _ in c._RULES)).encode()
        after = c.rewrite(before)
        with patch.multiple(c, BEFORE=c.digest(before), AFTER=c.digest(after)):
            self.assertEqual(c.transform(before), after)
            self.assertEqual(c.restore_title_version(after), before)
            self.assertEqual(c.restore_title_version(before), before)
            for bad in (after + b" ", after.replace(b"farmer-flash", b"other-flash"), b""):
                with self.assertRaises(ValueError):
                    c.restore_title_version(bad)
            with self.assertRaises(ValueError):
                c.transform(after)
        self.assertIn(b'fetch("./public-stats.json"', after)
        self.assertNotIn(b'github.io/chameleonjp_lab/public-stats.json', after)
        self.assertIn("実験場集計（累計）".encode(), after)
        self.assertIn("作品速報（累計）".encode(), after)
        self.assertIn(b"newest === previousTime", after)
        self.assertIn(b"if (publishedStats) return previous;", after)
        self.assertIn(b"if (publishedStats) { displayFarmerAggregate(); return true; }", after)

    def test_missing_and_duplicate_anchors_rejected(self):
        base = ("\n".join(a for a, _ in c._RULES)).encode()
        first = c._RULES[0][0].encode()
        for corrupted in (base.replace(first, b""), base + first):
            with self.assertRaises(ValueError):
                c.rewrite(corrupted)


if __name__ == "__main__":
    main()
