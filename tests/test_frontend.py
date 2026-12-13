"""Static front-end checks: every UI string a script asks for must exist, and every translation must map to a real key."""

import re
from pathlib import Path

JS = Path(__file__).resolve().parent.parent / "app" / "static" / "js"


def tables():
    src = (JS / "i18n.js").read_text(encoding="utf-8")
    out = {}
    for name in ("EN", "HI", "MR", "GU", "BN", "TA", "TE"):
        body = re.search(rf"const {name} = \{{(.*?)\n\}};", src, re.S).group(1)
        out[name] = set(re.findall(r"\b([a-z][a-z0-9_]*): ['\"`]", body))
    return out


def test_every_translation_key_exists_in_english():
    t = tables()
    for name, keys in t.items():
        assert keys - t["EN"] == set(), f"{name} has keys English lacks: {keys - t['EN']}"
    assert len(t["HI"]) >= len(t["EN"]) - 2 and len(t["MR"]) >= len(t["EN"]) - 2  # full Hindi and Marathi


def test_every_key_used_by_the_scripts_exists():
    t = tables()["EN"]
    used = set()
    for f in JS.glob("*.js"):
        used |= set(re.findall(r"\bt\('(\w+)'", f.read_text(encoding="utf-8")))
        used |= set(re.findall(r"\[['\"](chip_\w+|faq_\w+)['\"]", f.read_text(encoding="utf-8")))
        used |= set(re.findall(r"'(err_\w+|voice_\w+|nav_\w+)'", f.read_text(encoding="utf-8")))
    missing = {k for k in used if k not in t}
    assert not missing, f"UI strings used but undefined: {missing}"


def test_index_references_existing_assets():
    html = (JS.parent / "index.html").read_text(encoding="utf-8")
    for ref in re.findall(r'(?:src|href)="/static/([^"]+)"', html):
        assert (JS.parent / ref).exists(), ref
