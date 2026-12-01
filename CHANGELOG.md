# Changelog

## 2.0.1 (2026-12)

- Released under the MIT License (`LICENSE`).

## 2.0.0 (2026-12)

Rebuilt from a real reading project: what helped a beginner read, and what only looked busy.

### Added

- `find_papers.py`: question-driven arXiv search with **published-first** ranking. Each direction gets a
  plain search and an "accepted in the author comment" search; papers get a tier (top venue, other
  accepted, workshop, preprint). Accepted papers may be up to a year old, preprints 30 days. Papers
  already in the vault are skipped. `--id` looks up specific papers.
- `publication.py`: tier classifier tested on real arXiv comments, including the traps: "submitted to",
  ACL Rolling Review recommendations, workshops held at top venues, Findings tracks, bare venue names.
- `paper_text.py`: a page as numbered paragraphs `[p3¶2]` (rebuilt from PDF lines, hyphens joined,
  headings detected) so explanations and translations can cite exact places.
- `weekly_report.py`: read-only count of what the user wrote, not what tools generated.
- Quality card (`references/quality-card.md`): 含金量 as four questions (reviewed? evidence? new? useful?).
- Beginner answer format: direct answer first, short bullets, 中文（English） terms, `示例（非原文）`
  for added examples, `证据不足：` when the paper does not say it.
- Respect for other tools: files with `generated_by:` front matter are read-only; an automatic daily
  feed under `00_inbox/incoming/` is used instead of searching.
- `install.ps1` / `install.sh` for Codex, Claude Code and `~/.agents/skills`; keeps your
  `config.local.json` across reinstalls.
- Unit tests and `tools/check_release.py` (secrets, personal paths, required files).

### Removed (still available at tag `v1`)

- Whole-paper translation through gpt_academic and ChatPaper, the wrapper skills, MiMo and DeepSeek
  provider setup, translation manifests and reader integrity checks. Paragraph-level explanation and
  translation of the block being read replace them, with no API key.
- The author's demo vault profile (P1/P4).

### Changed

- `SKILL.md` is shorter and routes to one reference per task.
- Personal settings (research question, directions, top venues, vault path) come only from your
  `config.local.json`, never from the example file.

## 1.x

GPT Academic + ChatPaper full-paper bilingual readers, Reviewer Coach WARN memory, Obsidian vault
layout. See tag `v1`.
