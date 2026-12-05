#!/usr/bin/env bash
# PreToolUse guard against naming secret-bearing files. The checks live in block_secret_files.py beside this file
# (22 Nov 2026: moved to Python so wildcards, split quotes and variables can be read; it fails closed).
exec /usr/bin/python3 -I /Users/you/.claude/hooks/block_secret_files.py
