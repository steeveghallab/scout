#!/usr/bin/env python3
"""Pre-commit hook body — invoked only when config/secrets.yaml or the old config/config.yaml(.old) is staged
(see the `files` pattern in .pre-commit-config.yaml). Always fails: those files must
never be committed, no matter what changed in them."""

import sys

print("BLOCKED: config/secrets.yaml and config/config.yaml(.old) must never be committed.")
print("Unstage it: git restore --staged <file>")
sys.exit(1)
