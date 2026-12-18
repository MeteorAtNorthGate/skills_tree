"""Shared experiment paths, file checks and list of styles. Standard library only."""
import hashlib
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
LABS = ROOT / ".run-tmp/gui-atlas"
SHOTS = {"web":(1440,900),"desktop":(1440,900),"web-small":(1040,720),"desktop-small":(1040,720)}


def packages(root):
    styles = (root/"skills/gui-design/references/styles.md").read_text(encoding="utf8")
    names = ["gui-design", *re.findall(r"`\.\./\.\./(style-[a-z0-9-]+)/SKILL\.md`", styles)]
    if len(names)!=21 or len(set(names))!=21:
        raise ValueError("Check the GUI skill index before deploying")
    return names


def experiment_style(manifest):
    """Historical runs keep the actual package name and digest they used."""
    slug = manifest["case"]
    for prefix in ("style-", "gui-"):
        if set(manifest["skills"]) == {"gui-design", prefix + slug}:
            return prefix + slug
    raise ValueError(f"Unexpected skills for {slug}")


def save(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf8")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
