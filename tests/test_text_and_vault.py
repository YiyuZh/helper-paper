"""paper_text paragraphs, vault check/init, weekly report, and config rules. Offline."""
import datetime as dt
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "helper-paper" / "scripts"))
import check_paper_vault as vault_check  # noqa: E402
import helper_paper_config as cfg  # noqa: E402
import paper_text  # noqa: E402
import weekly_report  # noqa: E402

PAGE = """Stale-Document Poisoning:
When Outdated Retrieval Overrides Correct Model Answers
Abstract
Retrieval-augmented generation (RAG) is often used to ad-
dress outdated knowledge by providing external evidence. But
retrieval helps only when that evidence is still valid.
1 Introduction
Medical guidance can change faster than models can be re-
trained."""


class TextTests(unittest.TestCase):
    def test_paragraphs_headings_and_hyphens(self):
        parts = paper_text.segments(PAGE)
        texts = [t for t, _ in parts]
        self.assertIn(("Abstract", True), parts)
        self.assertIn(("1 Introduction", True), parts)
        self.assertTrue(any("to address outdated knowledge" in t for t in texts))
        self.assertTrue(any("can be retrained." in t for t in texts))
        self.assertEqual("".join(PAGE.split()).replace("-", ""), "".join("".join(texts).split()).replace("-", ""),
                         "no word may be lost or changed")

    def test_inline_abstract_heading_starts_its_own_paragraph(self):
        parts = paper_text.segments("Li Zhang and Kevin Ashley\nUniversity of Pittsburgh, USA\nAbstract. In case-based legal\nreasoning, lawyers compare cases.\nKeywords: legal factors, sparse autoencoders")
        self.assertEqual(parts[1:], [("Abstract", True), ("In case-based legal reasoning, lawyers compare cases.", False),
                                     ("Keywords", True), ("legal factors, sparse autoencoders", False)])
        self.assertFalse(parts[0][1])

    def test_long_paragraphs_split_at_sentences(self):
        parts = paper_text.segments(("This is a sentence. " * 200).strip())
        self.assertTrue(all(len(t) <= paper_text.MAX_SEGMENT for t, _ in parts))
        self.assertTrue(all(t.endswith(".") for t, _ in parts))

    def test_page_ranges(self):
        self.assertEqual(paper_text.parse_pages("1-3,5"), [1, 2, 3, 5])
        for bad in ("0", "1-60", ""):
            with self.assertRaises(ValueError):
                paper_text.parse_pages(bad)

    def test_cli_labels_paragraphs(self):
        with tempfile.TemporaryDirectory() as tmp:
            pdf = Path(tmp) / "p.pdf"
            pdf.write_bytes(b"%PDF-1.4 fixture")
            with patch.object(paper_text, "page_texts", return_value=({2: PAGE}, 9, "fixture")), \
                    patch("sys.stdout", new_callable=__import__("io").StringIO) as out:
                self.assertEqual(paper_text.main([str(pdf), "--pages", "2", "--json"]), 0)
        data = json.loads(out.getvalue())
        self.assertEqual(data["pages"][0]["paragraphs"][0]["id"], "p2¶1")
        self.assertTrue(any(p["heading"] for p in data["pages"][0]["paragraphs"]))


class VaultTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / "paper"

    def test_init_then_describe_generated_files_and_feed(self):
        created = vault_check.init_vault(self.root, force=False)
        self.assertIn("99_templates/精读一篇模板.md", created)
        (self.root / "000_开始这里.md").write_text("---\ntype: dashboard\ngenerated_by: some_pipeline.py\n---\n# x\n", encoding="utf-8")
        feed = self.root / "00_inbox" / "incoming" / "2026-11-27"
        feed.mkdir(parents=True)
        (feed / "meta.json").write_text(json.dumps([{"title": "T", "publication_tier": 0}]), encoding="utf-8")
        info = vault_check.describe(self.root)
        self.assertEqual(info["missing_dirs"], [])
        self.assertEqual(info["generated_files"], {"000_开始这里.md": "some_pipeline.py"})
        self.assertEqual(info["latest_feed"], {"day": "2026-11-27", "papers": 1, "has_publication_tier": True})
        vault_check.init_vault(self.root, force=True)
        self.assertIn("generated_by", (self.root / "000_开始这里.md").read_text(encoding="utf-8"),
                      "--force must never overwrite another tool's generated file")

    def test_weekly_report_counts_only_what_the_user_wrote(self):
        vault_check.init_vault(self.root, force=False)
        notes = self.root / "03_notes"
        (notes / "a.md").write_text("# A\n\n## 我的理解\n\n这篇论文研究检索到的旧证据如何让模型答错，作者用官方来源做对照。\n\n## 导师检查\n\nok\n", encoding="utf-8")
        (notes / "b.md").write_text("# B\n\n## 我的理解\n\n（用自己的话写。每读完一块写两三句。）\n", encoding="utf-8")
        (self.root / "02_daily" / "carry_over_todo.md").write_text("# 没读完的\n\n- Paper B：读到第 3 页，下次从方法开始。\n", encoding="utf-8")
        result = weekly_report.report(self.root, 7, dt.date.today())
        self.assertEqual([n["note"] for n in result["notes_with_own_understanding"]], ["03_notes/a.md"])
        self.assertEqual(len(result["carry_over"]), 1)
        self.assertIn("没读完", result["advice"])


class ConfigTests(unittest.TestCase):
    def test_directions_are_validated(self):
        good = {"a": {"query": "retrieval citation", "terms": ["citation"]}}
        self.assertEqual(cfg.validate_directions(good), {"a": ("retrieval citation", ("citation",))})
        for bad in ({}, {"a": {"query": "q"}}, {"a": {"query": "q", "terms": ["Upper"]}}, {"a": {"query": "", "terms": ["x"]}}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                cfg.validate_directions(bad)

    def test_example_topic_never_becomes_the_users_search(self):
        with tempfile.TemporaryDirectory() as tmp:
            example = Path(tmp) / "config.example.json"
            example.write_text(json.dumps({"research_question": "example", "directions": {"x": {"query": "q", "terms": ["q"]}},
                                           "daily_max": 2}), encoding="utf-8")
            with patch.object(cfg, "EXAMPLE_CONFIG", example), patch.object(cfg, "LOCAL_CONFIG", Path(tmp) / "missing.json"):
                config = cfg.load_config()
        self.assertEqual(cfg.directions(config), {})
        self.assertEqual(cfg.research_question(config), "")
        self.assertEqual(cfg.daily_max(config), 2)


if __name__ == "__main__":
    unittest.main()
