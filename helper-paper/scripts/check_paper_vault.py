#!/usr/bin/env python3
"""Check (or create with --init) a Helper Paper vault, and describe what is already there.

Besides the folder check it reports two things the skill must respect:
- files another tool generates (front matter `generated_by:`), which the skill reads but never edits;
- an automatic daily feed (00_inbox/incoming/YYYY-MM-DD/meta.json), which replaces searching.

Examples:
    python check_paper_vault.py --init --root "%USERPROFILE%\\Documents\\helper-paper-vault\\paper"
    python check_paper_vault.py              # uses HELPER_PAPER_VAULT_ROOT or config
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helper_paper_config import load_config, research_question, resolve_vault_root  # noqa: E402

REQUIRED_DIRS = ["00_inbox/pdfs", "01_candidates", "02_daily", "03_notes", "05_reviewer_coach", "98_system", "99_templates"]
DATE_DIR = re.compile(r"\d{4}-\d{2}-\d{2}")

STARTER: dict[str, str] = {
    "000_开始这里.md": """---
type: system
graph_exclude: true
---

# 开始这里

每天只做一件事：读懂一篇和你研究问题有关的论文里的一小块。

## 对 AI 说什么

- 开始今天：`start my day` 或 `今天读哪篇`
- 找论文：`围绕我的研究问题找 5 篇论文，已发表的优先`
- 判断值不值得读：`<arXiv 编号或标题> 有含金量吗`
- 带读：`导师带我读 <论文>，从摘要开始`；`解释第 3 页第 2 段`
- 检查理解：`我写完摘要的理解了，帮我检查`
- 没读完：`今天读到方法部分，明天继续`
- 回顾：`这周读得怎么样`

## 今天

（由 AI 在每天开始时更新。）
""",
    "paper_daily_orchestration_memory.md": """---
type: system
graph_exclude: true
---

# 阅读流程记忆

- 研究问题写在 `01_candidates/candidate_intake.md` 和 skill 的 `config.local.json`。
- 每天：先续读没读完的 → 没有再选一篇 → 一块一块读 → 每块写下自己的理解 → AI 检查。
- 读完的标准：用户写了自己的理解，AI 检查过，用户明确说读完了。生成了译文或导读不算读完。
""",
    "01_candidates/candidate_intake.md": """---
type: paper-candidate-intake
graph_exclude: true
---

# 候选论文

## 研究问题

未填写。用一两句话写下你想回答的问题，例如“检索增强生成的回答，引用能不能被核对？”。

## Candidate queue

暂无候选论文。说 `围绕我的研究问题找论文` 会把结果追加在这里。
""",
    "02_daily/carry_over_todo.md": """---
type: daily-paper-carry-over
graph_exclude: true
---

# 没读完的

当前未完成：暂无。
""",
    "98_system/README_paper_system.md": "# Paper System\n\n系统文件，不进入论文关系图。论文笔记放在 `03_notes/`。\n",
    "99_templates/精读一篇模板.md": """# <论文标题>

## 含金量卡

- 发表情况：（顶会/顶刊、其他录用、研讨会、预印本；写明来源，作者声明还是官网核验）
- 论文类型：（新方法 / 基准与评测 / 分析研究 / 综述 / 立场）
- 证据是否站得住：（数据从哪来、谁定的标准答案、有没有对照和基线、规模、能否复现）
- 新在哪里：（和已有工作比，多了什么）
- 和我的研究问题的关系：
- 结论：（推荐精读 / 扫读 / 只作参考 / 不读）

## 我的理解

（用自己的话写。每读完一块写两三句。）

## 导师检查

（AI 在这里写：哪里对、哪里偏了、原文依据 [p页¶段]。）

## 可以引用的地方

## 不能夸大的地方

## 相关论文
""",
    "99_templates/每日启动模板.md": "# <日期> 今天\n\n- 今天读：\n- 从哪里开始：\n- 读完写下的理解在：\n- 没读完，明天从：\n",
    "05_reviewer_coach/reviewer_learning_memory.md": "# reviewer learning memory\n\n暂无 active WARN。\n",
    "05_reviewer_coach/paper_real_learn_for_warn.md": "# paper real learn for warn\n\n暂无已归档 WARN。\n",
}


def init_vault(root: Path, *, force: bool) -> list[str]:
    created = []
    for rel in REQUIRED_DIRS:
        if not (root / rel).is_dir():
            (root / rel).mkdir(parents=True, exist_ok=True)
            created.append(rel + "/")
    for rel, text in STARTER.items():
        target = root / rel
        if target.exists() and not force:
            continue
        if target.exists() and generated_by(target):
            continue  # never overwrite another tool's generated file, even with --force
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8", newline="\n")
        created.append(rel)
    return created


def generated_by(path: Path) -> str:
    try:
        head = path.read_text(encoding="utf-8-sig", errors="ignore")[:600]
    except OSError:
        return ""
    match = re.search(r"^---\s*\n(.*?)\n---", head, re.S)
    if not match:
        return ""
    found = re.search(r"^generated_by:\s*(.+)$", match.group(1), re.M)
    return found.group(1).strip() if found else ""


def describe(root: Path) -> dict:
    missing = [rel for rel in REQUIRED_DIRS if not (root / rel).is_dir()]
    generated = {}
    for rel in ("000_开始这里.md", "02_daily/carry_over_todo.md", "01_candidates/candidate_intake.md"):
        tool = generated_by(root / rel) if (root / rel).is_file() else ""
        if tool:
            generated[rel] = tool
    feed_days = []
    incoming = root / "00_inbox" / "incoming"
    if incoming.is_dir():
        feed_days = sorted(d.name for d in incoming.iterdir() if d.is_dir() and DATE_DIR.fullmatch(d.name) and (d / "meta.json").is_file())
    latest = None
    if feed_days:
        try:
            metas = json.loads((incoming / feed_days[-1] / "meta.json").read_text(encoding="utf-8-sig"))
            latest = {"day": feed_days[-1], "papers": len(metas),
                      "has_publication_tier": any("publication_tier" in m for m in metas)}
        except (OSError, ValueError):
            latest = {"day": feed_days[-1], "papers": None, "has_publication_tier": False}
    return {"root": str(root), "missing_dirs": missing, "generated_files": generated,
            "daily_feed_days": len(feed_days), "latest_feed": latest,
            "notes": len(list((root / "03_notes").glob("*.md"))) if (root / "03_notes").is_dir() else 0,
            "research_question_in_config": bool(research_question(load_config()))}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", help="paper vault root; overrides HELPER_PAPER_VAULT_ROOT and config")
    parser.add_argument("--init", action="store_true", help="create missing folders and starter files")
    parser.add_argument("--force", action="store_true", help="with --init, rewrite starter files (never generated ones)")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    root = resolve_vault_root(args.root)
    if args.init:
        created = init_vault(root, force=args.force)
        print(f"[OK] vault ready at {root}; created {len(created)} item(s)")
        for item in created:
            print(f"  - {item}")
    if not root.is_dir():
        print(f"[FAIL] vault not found: {root}\nHint: run with --init, or set HELPER_PAPER_VAULT_ROOT.")
        return 1
    info = describe(root)
    if args.json:
        print(json.dumps(info, ensure_ascii=False, indent=2))
        return 0 if not info["missing_dirs"] else 1
    print(f"[{'OK' if not info['missing_dirs'] else 'FAIL'}] vault: {root}")
    for rel in info["missing_dirs"]:
        print(f"  - missing folder: {rel} (run with --init)")
    for rel, tool in info["generated_files"].items():
        print(f"[INFO] {rel} is generated by {tool}: read it, never edit it; write to 02_daily/ instead")
    if info["latest_feed"]:
        feed = info["latest_feed"]
        print(f"[INFO] daily feed: {info['daily_feed_days']} day(s), latest {feed['day']} with {feed['papers']} paper(s)"
              + ("; publication tiers included" if feed["has_publication_tier"] else ""))
    print(f"[INFO] notes in 03_notes: {info['notes']}")
    if not info["research_question_in_config"]:
        print("[TIP] no research_question in config.local.json yet; finding papers works best with one")
    return 0 if not info["missing_dirs"] else 1


if __name__ == "__main__":
    sys.exit(main())
