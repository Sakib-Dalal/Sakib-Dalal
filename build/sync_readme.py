"""Keeps the Selected work section of README.md in step with the WORK list in plate.py."""

import os
import re

import plate

ROOT = os.path.abspath(os.path.join(plate.HERE, ".."))
README = os.path.join(ROOT, "README.md")


def main():
    src = open(README).read()
    block = "## Selected work\n\n" + plate.work_block() + "\n\n## Record"
    new, n = re.subn(r"## Selected work\n.*?\n\n## Record", block, src, flags=re.S)
    if n != 1:
        raise SystemExit(f"expected one Selected work section, found {n}")
    open(README, "w").write(new)
    print(f"synced {len(plate.WORK)} work rows")


if __name__ == "__main__":
    main()
