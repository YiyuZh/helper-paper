#!/usr/bin/env python3
"""How much reading actually happened: a read-only weekly look at the paper vault.

Counts what the user wrote, not what tools generated, because collecting and translating papers
is easy to mistake for reading them:

- notes with the user's own understanding (a heading such as 我的理解 / 我的阅读理解 / 我的补充
  followed by real text) changed in the window;
- checked items (- [x]) in checklists changed in the window;
- daily notes, new candidates, and open carry-over items.

It ends with one suggestion. Nothing is written.

Examples:
    python weekly_report.py              # last 7 days
    python weekly_report.py --days 28 --json
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import helper_paper_config as cfg  # noqa: E402

OWN_HEADINGS = re.compile(r'^#{2,4}\s*(我的理解|我的阅读理解|我的补充|我的阅读理解与导师斧正|My understanding)[^\n]*$', re.M)
NEXT_HEADING = re.compile(r'^#{1,4}\s', re.M)
PLACEHOLDER = re.compile(r'^(?:[-*>]\s*)?(?:待填写|未填写|暂无|TODO|todo|（[^）]*）|\([^)]*\))?\s*$')
CHECKED = re.compile(r'^\s*[-*]\s*\[[xX]\]', re.M)
CANDIDATE_DAY = re.compile(r'^##\s*(\d{4}-\d{2}-\d{2})\s*候选论文', re.M)


def own_text(markdown: str) -> str:
    """Text the user wrote under their own-understanding headings, minus placeholders."""
    parts = []
    for match in OWN_HEADINGS.finditer(markdown):
        rest = markdown[match.end():]
        end = NEXT_HEADING.search(rest)
        section = rest[:end.start()] if end else rest
        lines = [line for line in section.splitlines() if line.strip() and not PLACEHOLDER.match(line.strip())
                 and not line.strip().startswith('<!--')]
        parts.extend(lines)
    return '\n'.join(parts).strip()


def report(vault: Path, days: int, today: dt.date) -> dict:
    since = dt.datetime.combine(today - dt.timedelta(days=days), dt.time())
    notes, checked, daily = [], 0, 0
    for path in vault.rglob('*.md'):
        rel = path.relative_to(vault)
        if any(part.startswith('.') or part.startswith('_') for part in rel.parts):
            continue
        try:
            changed = dt.datetime.fromtimestamp(path.stat().st_mtime)
        except OSError:
            continue
        if changed < since:
            continue
        text = path.read_text(encoding='utf-8-sig', errors='ignore')
        if rel.parts[0] == '02_daily' and path.name != 'carry_over_todo.md':
            daily += 1
        written = own_text(text)
        if len(written) >= 20:
            notes.append({'note': rel.as_posix(), 'chars': len(written), 'changed': changed.date().isoformat()})
        checked += len(CHECKED.findall(text))
    carry = vault / '02_daily' / 'carry_over_todo.md'
    open_items = []
    if carry.is_file():
        for line in carry.read_text(encoding='utf-8-sig', errors='ignore').splitlines():
            line = line.strip()
            if line.startswith(('- ', '* ')) and not line.startswith(('- [x]', '- [X]')) and '暂无' not in line:
                open_items.append(line[2:].strip())
    intake = vault / '01_candidates' / 'candidate_intake.md'
    new_candidate_days = []
    if intake.is_file():
        for day in CANDIDATE_DAY.findall(intake.read_text(encoding='utf-8-sig', errors='ignore')):
            if dt.date.fromisoformat(day) >= today - dt.timedelta(days=days):
                new_candidate_days.append(day)
    if not notes:
        advice = '这段时间没有写下自己的理解。下一次只读一篇里的一段（摘要或引言），用三句话写下它解决什么问题，然后请导师检查。'
    elif len(notes) < max(2, days // 7 * 2):
        advice = '有在读，但不多。保持节奏比加量重要：每次读完一段就写两三句理解，再请导师检查。'
    else:
        advice = '节奏不错。可以开始把几篇论文的发现放在一起比较，看它们对你的研究问题说了什么。'
    if open_items:
        advice += ' 先把没读完的那篇读完，再开新的。'
    return {'vault': str(vault), 'days': days, 'since': since.date().isoformat(), 'notes_with_own_understanding': notes,
            'checked_items': checked, 'daily_notes': daily, 'carry_over': open_items,
            'candidate_searches': new_candidate_days, 'advice': advice}


def main(argv=None, *, today: dt.date | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--vault', help='paper vault root (default: HELPER_PAPER_VAULT_ROOT or config)')
    parser.add_argument('--days', type=int, default=7)
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args(argv)
    vault = cfg.resolve_vault_root(args.vault)
    if not vault.is_dir():
        print(f'[FAIL] vault not found: {vault}', file=sys.stderr)
        return 1
    result = report(vault, args.days, today or dt.date.today())
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    print(f'## 阅读回顾（{result["since"]} 起，{args.days} 天）\n')
    print(f'- 写下自己理解的笔记：{len(result["notes_with_own_understanding"])} 篇')
    for item in result['notes_with_own_understanding'][:10]:
        print(f'  - {item["note"]}（{item["chars"]} 字，{item["changed"]}）')
    print(f'- 勾选完成的条目：{result["checked_items"]} 个')
    print(f'- 每日记录：{result["daily_notes"]} 篇；新检索候选：{len(result["candidate_searches"])} 次')
    carry = result['carry_over']
    if not carry:
        print('- 没读完的：无')
    else:
        print(f'- 没读完的（{len(carry)} 条，详见 02_daily/carry_over_todo.md）：')
        for item in carry[:5]:
            short = re.sub(r'[*`]', '', item)
            print(f'  - {short[:60]}{"…" if len(short) > 60 else ""}')
    print(f'\n建议：{result["advice"]}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
