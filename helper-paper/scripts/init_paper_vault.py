#!/usr/bin/env python3
"""Create a Helper Paper vault (same as: check_paper_vault.py --init)."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_paper_vault import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main(["--init", *sys.argv[1:]]))
