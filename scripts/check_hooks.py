"""
scripts/check_hooks.py — body of the check-hooks pre-commit hook (.pre-commit-config.yaml), run on every commit. It
refuses the commit when git's hooks folder has no pre-push hook: a push from this laptop would else run no check
(scripts/pre_push_check.py).
"""

import subprocess
import sys
from pathlib import Path


def main() -> int:
    hooks = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-path", "hooks"], capture_output=True,
                           text=True, encoding="utf-8", check=True).stdout.strip()
    if (Path(hooks) / "pre-push").is_file():
        return 0
    print("COMMIT REFUSED: this laptop has no pre-push hook, so a push would run no check.")
    print("Run once: python -m pre_commit install")
    return 1


if __name__ == "__main__":
    sys.exit(main())
