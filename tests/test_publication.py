"""Publication tiers from real arXiv author comments (collected 2026-11-26)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "helper-paper" / "scripts"))
import publication as pub  # noqa: E402

REAL = [
    ("Accepted as full paper at ICAIL 2026. Nominated for the Best Paper Award", "", 0, "ICAIL 2026"),
    ("NeurIPS 2026 Evaluation and Dataset Track. Law and AI", "", 0, "NeurIPS 2026"),
    ("Accepted to EMNLP 2026 (main conference). 21 pages", "", 0, "EMNLP 2026"),
    ("12 pages, 3 figures, 2 tables. Accepted at JURIX 2026, the 39th International Conference on Legal Knowledge", "", 0, "JURIX 2026"),
    ("18 pages, 4 figures. Extended version of a paper in KDD 2026 (32nd ACM SIGKDD Conference)", "", 0, "KDD 2026"),
    ("7 pages, 4 figures. Accepted at CIDR 2027", "", 1, "Accepted at CIDR 2027"),
    ("Accepted to Findings of EMNLP 2026", "", 1, "Findings of EMNLP 2026"),
    ("Accepted to the EMNLP 2026 Industry Track", "", 1, "Industry Track"),
    ("The work has been published in EMNLP 2026", "Findings of the Association for Computational Linguistics: EMNLP 2026", 1, "Findings"),
    ("Accepted at IEEE BigData 2026 as workshop paper: 8 pages, 4 figures", "", 2, "workshop paper"),
    ("32 pages, Agentic AI for Biological Discovery Workshop (NeurIPS 2026)", "", 2, "Workshop (NeurIPS 2026)"),
    ("Accepted at NeurIPS 2026, Workshop on Foundation Models for Law", "", 2, "Workshop on Foundation Models for Law"),
    ("Accepted by EMNLP NLLP 2026", "", 2, "NLLP"),
    ("ACL Rolling Review (August 2026 cycle) recommends that the paper be accepted at an *ACL conference", "", 3, None),
    ("Submitted to COLING 2027. 15 pages, 5 figures", "", 3, None),
    ("This version has not yet been accepted at ACL 2026", "", 3, None),
    ("Under review at ICLR 2027", "", 3, None),
    ("17 pages, 3 figures", "", 3, None),
    ("", "", 3, None),
]


class PublicationTests(unittest.TestCase):
    def test_real_comments(self):
        for comment, jref, tier, venue in REAL:
            with self.subTest(comment=comment[:40]):
                result = pub.classify({"comment": comment, "journal_ref": jref})
                self.assertEqual(result["tier"], tier)
                if venue is None:
                    self.assertIsNone(result["venue"])
                else:
                    self.assertIn(venue, result["venue"])
                    self.assertNotIn("pages", result["venue"])

    def test_labels_say_unverified(self):
        for comment, jref, tier, _ in REAL:
            result = pub.classify({"comment": comment, "journal_ref": jref})
            if tier < 3:
                self.assertIn("未独立核验", result["label"])
            else:
                self.assertTrue(result["label"].startswith("预印本"))

    def test_extra_venues_from_config(self):
        self.assertEqual(pub.classify({"comment": "Accepted at CHI 2027"})["tier"], 1)
        pub.with_extra_venues(["CHI"])
        try:
            self.assertEqual(pub.classify({"comment": "Accepted at CHI 2027"})["tier"], 0)
        finally:
            pub.TOP_VENUES = tuple(v for v in pub.TOP_VENUES if v != "CHI")
            pub.with_extra_venues([])
            pub._TOP = pub.re.compile(r'(?<![A-Za-z])(' + '|'.join(pub.re.escape(v) for v in pub.TOP_VENUES) + r')(?![A-Za-z])', pub.re.I)


if __name__ == "__main__":
    unittest.main()
