#!/usr/bin/env python3
"""Pre-commit hook body — invoked only when config/config.yaml or a *.db file is staged
(see the `files` pattern in .pre-commit-config.yaml). Always fails: those files must
never be committed, no matter what changed in them."""

import sys

print("BLOCKED: config/config.yaml and *.db files must never be committed (see root")
print("CLAUDE.md rule 10). Unstage it: git restore --staged <file>")
sys.exit(1)
