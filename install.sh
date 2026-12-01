#!/usr/bin/env bash
# Install helper-paper for Codex and Claude Code (macOS / Linux).
# Usage: ./install.sh [codex] [claude] [agents]     (default: codex claude)
set -euo pipefail
src="$(cd "$(dirname "$0")" && pwd)/helper-paper"
[ -f "$src/SKILL.md" ] || { echo "SKILL.md not found under $src" >&2; exit 1; }
targets=("$@"); [ ${#targets[@]} -eq 0 ] && targets=(codex claude)
for t in "${targets[@]}"; do
  case "$t" in
    codex) root="$HOME/.codex/skills" ;;
    claude) root="$HOME/.claude/skills" ;;
    agents) root="$HOME/.agents/skills" ;;
    *) echo "unknown target: $t" >&2; exit 2 ;;
  esac
  dest="$root/helper-paper"
  mkdir -p "$root"
  keep=""
  if [ -d "$dest" ]; then
    [ -f "$dest/config.local.json" ] && keep="$(mktemp)" && cp "$dest/config.local.json" "$keep"
    # Backups live outside the skills folder: a copy with its own SKILL.md there would load as a second skill.
    mkdir -p "$HOME/.helper-paper-backups"
    backup="$HOME/.helper-paper-backups/$(basename "$(dirname "$root")")-$(date +%Y%m%d-%H%M%S)"
    mv "$dest" "$backup" && echo "[OK] previous version kept at $backup"
  fi
  cp -R "$src" "$dest"
  find "$dest" -name __pycache__ -type d -prune -exec rm -rf {} +
  rm -rf "$dest/evals"   # test cases stay in the repo
  [ -n "$keep" ] && mv "$keep" "$dest/config.local.json" && echo "[OK] kept your config.local.json"
  echo "[OK] installed helper-paper to $dest"
done
echo
echo "Next: copy config.example.json to config.local.json in the installed folder, fill research_question,"
echo "then run scripts/init_paper_vault.py --root <your vault>/paper and say 'start my day'."
