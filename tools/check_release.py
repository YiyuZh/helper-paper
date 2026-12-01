#!/usr/bin/env python3
"""Release gate for the public helper-paper repository (maintainers only; not installed).

Fails when the files that would be published contain secrets, personal paths, private files, or
miss required files, and runs the unit tests.

    python tools/check_release.py
    python tools/check_release.py --forbid "my-server.example" --forbid "My Name"   # extra private strings
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = [
    "README.md", "CHANGELOG.md", "LICENSE", "install.ps1", "install.sh",
    "helper-paper/SKILL.md", "helper-paper/config.example.json", "helper-paper/agents/openai.yaml",
    "helper-paper/references/daily-loop.md", "helper-paper/references/finding-papers.md",
    "helper-paper/references/quality-card.md", "helper-paper/references/reading-coach.md",
    "helper-paper/references/reviewer-coach.md", "helper-paper/references/vault.md",
    "helper-paper/scripts/find_papers.py", "helper-paper/scripts/publication.py",
    "helper-paper/scripts/paper_text.py", "helper-paper/scripts/weekly_report.py",
    "helper-paper/scripts/check_paper_vault.py", "helper-paper/scripts/init_paper_vault.py",
    "helper-paper/scripts/helper_paper_config.py",
]
FORBIDDEN_NAMES = {".env", "config.local.json", "apikey.ini"}
FORBIDDEN_EXTS = {".pdf", ".docx", ".pptx", ".xlsx", ".sqlite3", ".db"}
SECRETS = [re.compile(p) for p in (
    r"sk-[A-Za-z0-9]{24,}", r"tp-[A-Za-z0-9]{24,}", r"gh[pousr]_[A-Za-z0-9]{24,}", r"AIza[0-9A-Za-z_-]{20,}",
    r"(?i)(api[_-]?key|secret|token|password)\s*[:=]\s*[\"']?[A-Za-z0-9._-]{16,}", r"(?i)bearer\s+[A-Za-z0-9._-]{20,}")]
PERSONAL = [re.compile(p) for p in (r"(?i)\b[A-Z]:\\Users\\(?!<)[A-Za-z0-9._-]+\\", r"/Users/(?!<)[a-z0-9._-]+/", r"/home/(?!<)[a-z0-9._-]+/")]


def published_files() -> list[str]:
    out = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--cached", "--others", "--exclude-standard"],
                         capture_output=True, text=True, encoding="utf-8", check=True).stdout
    return sorted({line for line in out.splitlines() if line and (ROOT / line).is_file()})


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--forbid", action="append", default=[], help="extra private string that must not appear")
    parser.add_argument("--skip-tests", action="store_true")
    args = parser.parse_args(argv)
    issues = []
    files = published_files()
    for rel in REQUIRED:
        if rel not in files:
            issues.append(f"missing required file: {rel}")
    for rel in files:
        path = ROOT / rel
        if path.name in FORBIDDEN_NAMES or path.suffix.lower() in FORBIDDEN_EXTS:
            issues.append(f"private or binary file would be published: {rel}")
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for pattern in SECRETS:
            if pattern.search(text):
                issues.append(f"secret-like text in {rel}: {pattern.pattern}")
        for pattern in PERSONAL:
            if pattern.search(text) and rel != "tools/check_release.py":
                issues.append(f"personal path in {rel}: {pattern.search(text).group(0)}")
        for word in args.forbid:
            if word and word.lower() in text.lower():
                issues.append(f"private string {word!r} in {rel}")
    skill = (ROOT / "helper-paper/SKILL.md").read_text(encoding="utf-8") if (ROOT / "helper-paper/SKILL.md").exists() else ""
    if not re.match(r"^---\nname: helper-paper\ndescription: .+\n---\n", skill, re.S):
        issues.append("SKILL.md front matter must start with name and description")
    if len(skill.splitlines()) > 500:
        issues.append("SKILL.md is over 500 lines")
    if not args.skip_tests:
        run = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", str(ROOT / "tests"), "-q"],
                             capture_output=True, text=True, encoding="utf-8", cwd=ROOT)
        if run.returncode:
            issues.append("unit tests failed:\n" + (run.stderr or run.stdout)[-2000:])
    for issue in issues:
        print(f"[FAIL] {issue}")
    print(f"[{'OK' if not issues else 'FAIL'}] checked {len(files)} file(s)")
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
