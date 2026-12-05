"""Swap the placeholder home folder /Users/you for yours in every text file of this repository.
Run once after cloning to ~/Summercloude/claude-agents:  /usr/bin/python3 -I tools/set_paths.py"""
import os, pathlib

PLACEHOLDER = "/Users/" + "you"  # split, so this file never rewrites itself
TEXT = {".md", ".py", ".sh", ".swift", ".json", ".txt", ".html", ".svg"}

repo = pathlib.Path(__file__).resolve().parent.parent
home = str(pathlib.Path.home())
if home == PLACEHOLDER:
    raise SystemExit("your home folder is already /Users/you; nothing to do")
changed = 0
for p in repo.rglob("*"):
    if ".git" in p.parts or not p.is_file() or p.is_symlink() or p.suffix not in TEXT:
        continue
    t = p.read_text(encoding="utf-8")
    if PLACEHOLDER in t:
        p.write_text(t.replace(PLACEHOLDER, home), encoding="utf-8")
        changed += 1
print(f"set {home} in {changed} files")
