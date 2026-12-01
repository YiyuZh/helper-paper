#!/usr/bin/env python3
"""Find recent arXiv papers for the user's research question, published papers first.

For each direction (a search query plus relevance terms, from config.local.json or --query) it
runs two arXiv API searches, newest first: the plain query, and the same query restricted to
papers whose author comment mentions "accepted". Each result gets a publication tier from
publication.py (0 top venue, 1 other accepted, 2 workshop, 3 preprint). Accepted papers may be up
to --accepted-days old (default a year), preprints only --days (default 30): a reviewed paper stays
worth reading longer, and acceptance is often added weeks after the first version. Papers already
in the vault are skipped. --id looks up specific papers instead of searching.

Ranking: tier, then whether the abstract shows an evaluation and something measurable, then the
number of matched terms, then newest. Standard library only; no API key. arXiv asks for at most
one request every 3 seconds, which this script keeps.

Examples:
    python find_papers.py                         # all directions in config.local.json
    python find_papers.py --query "retrieval augmented generation citation" --days 30
    python find_papers.py --top 8 --write         # also append the list to 01_candidates/candidate_intake.md
    python find_papers.py --json > candidates.json
    python find_papers.py --id 2609.31342        # status, versions and abstract of one paper
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import helper_paper_config as cfg  # noqa: E402
import publication  # noqa: E402

API = "https://export.arxiv.org/api/query"
ATOM = "{http://www.w3.org/2005/Atom}"
ARXIV = "{http://arxiv.org/schemas/atom}"
USER_AGENT = "helper-paper/2.0 (paper reading skill; https://github.com/YiyuZh/helper-paper)"
ARXIV_ID = re.compile(r"(?<![\d.])(\d{4}\.\d{4,5})(?:v(\d+))?(?![\d])")
EVALUATION = ("experiment", "evaluat", "benchmark", "randomized", "empirical", "user study")
MEASURABLE = ("dataset", "baseline", "accuracy", "f1", "latency", "ablation", "human annotat", "code", "reproduc")
STOPWORDS = {"the", "and", "for", "with", "from", "into", "using", "based", "towards", "toward", "via", "of", "in", "on", "a", "an"}


class ArxivClient:
    """Bounded arXiv API reads with the 3-second spacing arXiv asks for."""

    def __init__(self, delay: float = 3.1, timeout: float = 30, fetch=None):
        self.delay, self.timeout, self.last = delay, timeout, 0.0
        self.fetch = fetch or self._fetch

    def _fetch(self, url: str) -> bytes:
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(request, timeout=self.timeout) as response:
            return response.read(8 * 1024 * 1024)

    def search(self, search_query: str, max_results: int) -> bytes:
        params = {"search_query": search_query, "start": "0", "max_results": str(max_results),
                  "sortBy": "submittedDate", "sortOrder": "descending"}
        return self._get(API + "?" + urllib.parse.urlencode(params))

    def by_ids(self, ids: list[str]) -> bytes:
        return self._get(API + "?" + urllib.parse.urlencode({"id_list": ",".join(ids), "max_results": str(len(ids))}))

    def _get(self, url: str) -> bytes:
        for attempt in range(3):
            wait = self.delay - (time.monotonic() - self.last)
            if wait > 0 and self.fetch == self._fetch:
                time.sleep(wait)
            self.last = time.monotonic()
            try:
                return self.fetch(url)
            except (urllib.error.URLError, TimeoutError, OSError):
                if attempt == 2:
                    raise
                time.sleep(5 * (attempt + 1))
        raise RuntimeError("unreachable")


def api_query(query: str, accepted_only: bool) -> str:
    """All query words must appear (like arXiv's own search box); optionally require "accepted" in the comment."""
    words = [w for w in re.findall(r"[A-Za-z0-9][A-Za-z0-9\-]*", query) if w.lower() not in STOPWORDS]
    if not words:
        raise ValueError(f"query has no searchable words: {query!r}")
    expression = " AND ".join(f"all:{w}" for w in words[:8])
    return expression + (" AND co:accepted" if accepted_only else "")


def parse_feed(raw: bytes) -> list[dict]:
    root = ET.fromstring(raw)
    if root.tag != ATOM + "feed":
        raise ValueError("arXiv did not return an Atom feed")
    records = []
    for entry in root.findall(ATOM + "entry"):
        def text(tag: str, ns: str = ATOM) -> str:
            node = entry.find(ns + tag)
            return " ".join((node.text or "").split()) if node is not None else ""
        identifier = text("id")
        match = ARXIV_ID.search(identifier)
        if not match or not text("title"):
            continue  # arXiv puts an "Error" entry here for bad queries
        base, version = match.group(1), match.group(2) or "1"
        primary = entry.find(ARXIV + "primary_category")
        records.append({
            "arxiv_id": f"{base}v{version}", "base_id": base,
            "title": text("title"), "abstract": text("summary"),
            "published": text("published")[:10], "updated": text("updated")[:10],
            "authors": [" ".join((a.findtext(ATOM + "name") or "").split()) for a in entry.findall(ATOM + "author")],
            "category": primary.get("term", "") if primary is not None else "",
            "comment": text("comment", ARXIV)[:500], "journal_ref": text("journal_ref", ARXIV)[:500],
            "doi": text("doi", ARXIV),
            "abs_url": f"https://arxiv.org/abs/{base}v{version}", "pdf_url": f"https://arxiv.org/pdf/{base}v{version}",
        })
    return records


def known_ids(vault: Path, limit_bytes: int = 40 * 1024 * 1024) -> set[str]:
    """arXiv ids already mentioned in the vault (file names and Markdown/JSON text)."""
    found: set[str] = set()
    if not vault.is_dir():
        return found
    read = 0
    for path in vault.rglob("*"):
        if any(part.startswith(".") for part in path.relative_to(vault).parts):
            continue
        found.update(m.group(1) for m in ARXIV_ID.finditer(path.name))
        if path.is_file() and path.suffix.lower() in (".md", ".json") and read < limit_bytes:
            try:
                data = path.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            read += len(data)
            found.update(m.group(1) for m in ARXIV_ID.finditer(data))
    return found


def screen(record: dict, terms: tuple[str, ...], today: dt.date, days: int, accepted_days: int, known: set[str]) -> tuple[bool, str, dict]:
    pub = publication.classify(record)
    text = (record["title"] + " " + record["abstract"]).lower()
    hits = sorted({t for t in terms if t in text})
    facts = {"tier": pub["tier"], "label": pub["label"], "venue": pub["venue"], "status": pub["status"],
             "matched_terms": hits,
             "evaluation": any(t in text for t in EVALUATION), "measurable": any(t in text for t in MEASURABLE)}
    if record["base_id"] in known:
        return False, "已在论文库中", facts
    if not hits:
        return False, "标题和摘要里没有方向词", facts
    try:
        age = (today - dt.date.fromisoformat(record["published"])).days
    except ValueError:
        return False, "缺少日期", facts
    window = accepted_days if pub["tier"] < 3 else days
    facts["age_days"] = age
    if age > window:
        return False, f"超过 {window} 天" + ("（已录用）" if pub["tier"] < 3 else "（预印本）"), facts
    return True, "kept", facts


def rank_key(item: dict):
    return (item["tier"], -(item["evaluation"] and item["measurable"]), -len(item["matched_terms"]),
            -int(item["published"].replace("-", "") or 0))


def find(directions, *, client: ArxivClient, vault: Path, today: dt.date, days: int, accepted_days: int,
         per_query: int, accepted_search: bool = True) -> tuple[list[dict], dict]:
    known = known_ids(vault)
    kept: dict[str, dict] = {}
    report = {"searches": 0, "seen": 0, "skipped": {}}
    for name, (query, terms) in directions.items():
        for accepted_only in ((False, True) if accepted_search else (False,)):
            records = parse_feed(client.search(api_query(query, accepted_only), per_query))
            report["searches"] += 1
            for record in records:
                report["seen"] += 1
                ok, reason, facts = screen(record, terms, today, days, accepted_days, known)
                if not ok:
                    report["skipped"][reason] = report["skipped"].get(reason, 0) + 1
                    continue
                item = kept.setdefault(record["base_id"], {**record, **facts, "directions": []})
                if name not in item["directions"]:
                    item["directions"].append(name)
    return sorted(kept.values(), key=rank_key), report


def limit_per_direction(items: list[dict], top: int, per_direction: int) -> list[dict]:
    chosen, counts = [], {}
    for item in items:
        direction = item["directions"][0]
        if counts.get(direction, 0) >= per_direction:
            continue
        counts[direction] = counts.get(direction, 0) + 1
        chosen.append(item)
        if len(chosen) == top:
            break
    return chosen


def markdown(items: list[dict], report: dict, today: dt.date) -> str:
    lines = [f"## {today.isoformat()} 候选论文（find_papers.py）", "",
             "| # | 发表情况 | 论文 | 首次公开 | 方向 | 链接 |", "|---|---|---|---|---|---|"]
    for i, item in enumerate(items, 1):
        status = {0: "顶会/顶刊", 1: "已录用", 2: "研讨会", 3: "预印本"}[item["tier"]]
        if item["tier"] < 3:
            status += f"：{item['venue']}"
        title = item["title"].replace("|", "/")
        lines.append(f"| {i} | {status} | {title} | {item['published']} | {'、'.join(item['directions'])} | [{item['arxiv_id']}]({item['abs_url']}) |")
    if not items:
        lines.append("| - | - | 这次没有符合条件的论文 | - | - | - |")
    skipped = "；".join(f"{reason} {count} 篇" for reason, count in sorted(report["skipped"].items()))
    lines += ["", f"- 共检索 {report['searches']} 次，看过 {report['seen']} 条。排除：{skipped or '无'}。",
              "- 发表情况来自作者在 arXiv 的备注，未独立核验；精读前请在会议或期刊官网确认。", ""]
    return "\n".join(lines)


def append_candidates(vault: Path, block: str, items: list[dict]) -> Path:
    path = vault / "01_candidates" / "candidate_intake.md"
    existing = path.read_text(encoding="utf-8") if path.exists() else "# candidate intake\n\n## Candidate queue\n\n"
    fresh = [i for i in items if i["base_id"] not in existing]
    if not fresh:
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(existing.rstrip("\n") + "\n\n" + block, encoding="utf-8", newline="\n")
    return path


def lookup(ids: list[str], client, *, as_json: bool) -> int:
    """Publication status, versions and abstract for specific papers: the facts behind a quality card."""
    wanted = []
    for raw in ids:
        for part in raw.split(","):
            match = ARXIV_ID.search(part.strip())
            if not match:
                print(f"[FAIL] not an arXiv id: {part!r}", file=sys.stderr)
                return 2
            wanted.append(match.group(0))
    try:
        records = parse_feed(client.by_ids(wanted))
    except (urllib.error.URLError, TimeoutError, OSError, ET.ParseError, ValueError) as exc:
        print(f"[FAIL] arXiv lookup failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 3
    for record in records:
        record.update({k: v for k, v in publication.classify(record).items() if k in ("tier", "label", "venue", "status")})
    if as_json:
        print(json.dumps(records, ensure_ascii=False, indent=2))
        return 0
    for r in records:
        print(f"## {r['title']}\n\n- arXiv：[{r['arxiv_id']}]({r['abs_url']})，首次公开 {r['published']}，最近更新 {r['updated']}"
              f"\n- 发表情况：{r['label']}\n- 作者备注：{r['comment'] or '（无）'}\n- 期刊引用：{r['journal_ref'] or '（无）'}"
              f"\n- 作者：{', '.join(r['authors'][:6])}{' 等' if len(r['authors']) > 6 else ''}\n\n{r['abstract']}\n")
    missing = set(i.split('v')[0] for i in wanted) - {r['base_id'] for r in records}
    for base in sorted(missing):
        print(f"[WARN] arXiv returned nothing for {base}")
    return 0


def main(argv=None, *, client: ArxivClient | None = None, today: dt.date | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--id", action="append", help="look up these arXiv ids (status, abstract) instead of searching")
    parser.add_argument("--direction", action="append", help="only these direction names from config")
    parser.add_argument("--query", help="ad-hoc search instead of the configured directions")
    parser.add_argument("--terms", help="comma-separated relevance terms for --query (default: its words)")
    parser.add_argument("--days", type=int, default=30, help="window for preprints in days (default 30)")
    parser.add_argument("--accepted-days", type=int, default=365, help="window for accepted papers in days (default 365)")
    parser.add_argument("--per-query", type=int, default=15, help="results per arXiv search (default 15)")
    parser.add_argument("--top", type=int, default=8, help="how many to list (default 8)")
    parser.add_argument("--per-direction", type=int, default=3, help="at most this many per direction (default 3)")
    parser.add_argument("--no-accepted-search", action="store_true", help="skip the extra accepted-only search")
    parser.add_argument("--top-venue", action="append", default=[], help="extra top venue name for your field")
    parser.add_argument("--vault", help="paper vault root (default: HELPER_PAPER_VAULT_ROOT or config)")
    parser.add_argument("--write", action="store_true", help="append the list to 01_candidates/candidate_intake.md")
    parser.add_argument("--json", action="store_true", help="print JSON instead of Markdown")
    args = parser.parse_args(argv)

    config = cfg.load_config()
    publication.with_extra_venues(cfg.top_venues(config) + args.top_venue)
    if args.id:
        return lookup(args.id, client or ArxivClient(), as_json=args.json)
    if args.query:
        terms = [t.strip().lower() for t in (args.terms or "").split(",") if t.strip()] or \
                [w.lower() for w in re.findall(r"[A-Za-z][A-Za-z\-]{3,}", args.query) if w.lower() not in STOPWORDS]
        directions = {"query": (args.query, tuple(terms))}
    else:
        try:
            directions = cfg.directions(config)
        except ValueError as exc:
            parser.error(f"config directions: {exc}")
        if args.direction:
            directions = {k: v for k, v in directions.items() if k in args.direction}
        if not directions:
            parser.error("no directions: set \"directions\" in config.local.json or pass --query")
    vault = cfg.resolve_vault_root(args.vault)
    today = today or dt.date.today()
    try:
        items, report = find(directions, client=client or ArxivClient(), vault=vault, today=today,
                             days=args.days, accepted_days=args.accepted_days, per_query=args.per_query,
                             accepted_search=not args.no_accepted_search)
    except (urllib.error.URLError, TimeoutError, OSError, ET.ParseError, ValueError) as exc:
        print(f"[FAIL] arXiv search failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 3
    chosen = limit_per_direction(items, args.top, args.per_direction)
    if args.json:
        print(json.dumps({"date": today.isoformat(), "candidates": chosen, "report": report}, ensure_ascii=False, indent=2))
    else:
        block = markdown(chosen, report, today)
        print(block)
        if args.write:
            print(f"[OK] written to {append_candidates(vault, block, chosen)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
