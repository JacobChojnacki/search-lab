"""Turn a report into one self-contained HTML file."""
from __future__ import annotations

import json

from pathlib import Path

WEB = Path(__file__).parent / "web"
SCRIPTS = ("three.min.js", "draw.js", "gl.js", "game.js", "code.js", "learn.js", "tree.js", "app.js")


def _safe(value) -> str:
    """JSON that can sit inside a <script> element: no text in it can close the element."""
    return json.dumps(value, separators=(",", ":")).replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def replay_page(report) -> str:
    page = (WEB / "index.html").read_text(encoding="utf-8")
    data = _safe({"problem": report.problem, "runs": report.runs})
    page = page.replace('<link rel="stylesheet" href="style.css">', f"<style>{(WEB / 'style.css').read_text(encoding='utf-8')}</style>")
    scripts = "\n".join((WEB / name).read_text(encoding="utf-8") for name in SCRIPTS)
    tags = "\n".join(f'<script src="{name}"></script>' for name in SCRIPTS)
    return page.replace(tags, f"<script>window.REPLAY={data}</script>\n<script>{scripts}</script>")
