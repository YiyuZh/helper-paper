"""find_papers.py with a recorded arXiv feed: no network."""
import contextlib
import datetime as dt
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "helper-paper" / "scripts"))
import find_papers as fp  # noqa: E402

TODAY = dt.date(2026, 11, 27)


def entry(base, version, title, abstract, published, comment="", jref=""):
    extra = (f"<arxiv:comment>{comment}</arxiv:comment>" if comment else "") + \
            (f"<arxiv:journal_ref>{jref}</arxiv:journal_ref>" if jref else "")
    return (f"<entry><id>http://arxiv.org/abs/{base}v{version}</id><title>{title}</title><summary>{abstract}</summary>"
            f"<published>{published}T00:00:00Z</published><updated>{published}T00:00:00Z</updated>"
            f"<author><name>Ada Author</name></author><arxiv:primary_category term='cs.CL'/>{extra}</entry>")


def feed(*entries):
    return ("<?xml version='1.0'?><feed xmlns='http://www.w3.org/2005/Atom' xmlns:arxiv='http://arxiv.org/schemas/atom'>"
            + "".join(entries) + "</feed>").encode()


EVIDENCE = "We evaluate on a benchmark dataset against a strong baseline and report accuracy."
PLAIN = feed(
    entry("2611.00001", 1, "Citation checking for legal answers", "Legal citation study. " + EVIDENCE, "2026-11-25"),
    entry("2611.00002", 2, "A preprint that is too old", "Legal citation work. " + EVIDENCE, "2026-10-01"),
    entry("2611.00003", 1, "Unrelated robotics", "Robots walk. " + EVIDENCE, "2026-11-26"),
    entry("2611.00004", 1, "Already read legal paper", "Legal citation. " + EVIDENCE, "2026-11-26"),
)
ACCEPTED = feed(
    entry("2610.00009", 1, "Statutory QA over time", "Legal question answering with citation. " + EVIDENCE, "2026-10-01",
          comment="Accepted at ICAIL 2026"),
    entry("2611.00001", 1, "Citation checking for legal answers", "Legal citation study. " + EVIDENCE, "2026-11-25"),
    entry("2608.00007", 1, "Workshop legal paper", "Legal citation position paper.", "2026-09-15",
          comment="Accepted at the NLLP Workshop 2026"),
)


class Client:
    def __init__(self):
        self.queries = []

    def search(self, search_query, max_results):
        self.queries.append(search_query)
        return ACCEPTED if "co:accepted" in search_query else PLAIN

    def by_ids(self, ids):
        self.queries.append(ids)
        return ACCEPTED


class FindPapersTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.vault = Path(temporary.name) / "paper"
        (self.vault / "03_notes").mkdir(parents=True)
        (self.vault / "03_notes" / "read.md").write_text("Read before: https://arxiv.org/abs/2611.00004v1", encoding="utf-8")

    def run_find(self, **kwargs):
        directions = {"法律": ("legal citation", ("legal", "citation"))}
        return fp.find(directions, client=Client(), vault=self.vault, today=TODAY, days=14, accepted_days=90,
                       per_query=15, **kwargs)

    def test_query_requires_all_words_and_accepted_comment(self):
        self.assertEqual(fp.api_query("legal question answering", False), "all:legal AND all:question AND all:answering")
        self.assertTrue(fp.api_query("legal citation", True).endswith(" AND co:accepted"))
        with self.assertRaises(ValueError):
            fp.api_query("the of", False)

    def test_parses_versions_comments_and_journal_refs(self):
        records = fp.parse_feed(feed(entry("2611.12345", 3, "T", "A", "2026-11-01", comment="Accepted at ACL 2026", jref="ACL 2026")))
        self.assertEqual(records[0]["arxiv_id"], "2611.12345v3")
        self.assertEqual((records[0]["comment"], records[0]["journal_ref"]), ("Accepted at ACL 2026", "ACL 2026"))
        self.assertEqual(records[0]["pdf_url"], "https://arxiv.org/pdf/2611.12345v3")

    def test_published_first_windows_relevance_and_vault_dedupe(self):
        items, report = self.run_find()
        self.assertEqual([i["base_id"] for i in items], ["2610.00009", "2608.00007", "2611.00001"])
        self.assertEqual([i["tier"] for i in items], [0, 2, 3])
        self.assertEqual(report["searches"], 2)
        self.assertEqual(report["skipped"]["已在论文库中"], 1)
        self.assertEqual(report["skipped"]["标题和摘要里没有方向词"], 1)
        self.assertEqual(report["skipped"]["超过 14 天（预印本）"], 1)

    def test_without_accepted_search_only_plain_results(self):
        items, report = self.run_find(accepted_search=False)
        self.assertEqual([i["base_id"] for i in items], ["2611.00001"])
        self.assertEqual(report["searches"], 1)

    def test_markdown_and_candidate_file_without_duplicates(self):
        items, report = self.run_find()
        block = fp.markdown(items, report, TODAY)
        self.assertIn("顶会/顶刊：ICAIL 2026", block)
        self.assertIn("未独立核验", block)
        path = fp.append_candidates(self.vault, block, items)
        first = path.read_text(encoding="utf-8")
        fp.append_candidates(self.vault, block, items)
        self.assertEqual(path.read_text(encoding="utf-8"), first)

    def test_cli_query_json(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = fp.main(["--query", "legal citation", "--json", "--vault", str(self.vault)], client=Client(), today=TODAY)
        self.assertEqual(code, 0)
        data = json.loads(out.getvalue())
        self.assertEqual(data["candidates"][0]["base_id"], "2610.00009")

    def test_id_lookup_reports_status_and_abstract(self):
        client, out = Client(), io.StringIO()
        with contextlib.redirect_stdout(out):
            code = fp.main(["--id", "2610.00009v1,2608.00007"], client=client, today=TODAY)
        self.assertEqual(code, 0)
        self.assertEqual(client.queries, [["2610.00009v1", "2608.00007"]])
        self.assertIn("发表情况：顶会/顶刊：ICAIL 2026", out.getvalue())
        self.assertIn("Legal question answering with citation.", out.getvalue())
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(fp.main(["--id", "not-an-id"], client=Client(), today=TODAY), 2)

    def test_cli_without_directions_explains_what_to_do(self):
        with patch.object(fp.cfg, "load_config", return_value={}), self.assertRaises(SystemExit) as stop, \
                contextlib.redirect_stderr(io.StringIO()) as err:
            fp.main(["--vault", str(self.vault)], client=Client(), today=TODAY)
        self.assertEqual(stop.exception.code, 2)
        self.assertIn("config.local.json", err.getvalue())


if __name__ == "__main__":
    unittest.main()
