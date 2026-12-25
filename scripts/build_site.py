"""Build the hosted version of the lab: static files, with this package running inside the browser through Pyodide.

    npm pack pyodide@314.0.8 && tar xzf pyodide-314.0.8.tgz        # unpacks into ./package
    python scripts/build_site.py package site
"""
import json
import shutil
import sys
import zipfile

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from zto.lab.api import STARTERS, catalog, compare, handle, load  # noqa: E402
from zto.lab.player import SCRIPTS, WEB  # noqa: E402


def lines(records) -> str:
    """A JSON array with one record per line."""
    return "[\n" + ",\n".join(json.dumps(r) for r in records) + "\n]\n"


def main(pyodide: Path, out: Path):
    (out / "py").mkdir(parents=True, exist_ok=True)
    for name in (*SCRIPTS, "three.LICENSE.txt", "style.css", "worker.js", "benchmark.json", "tree.json"):
        shutil.copy(WEB / name, out / name)
    page = (WEB / "index.html").read_text(encoding="utf-8")
    (out / "index.html").write_text(page.replace('name="engine" content="server"', 'name="engine" content="worker"'), encoding="utf-8")
    (out / "catalog.json").write_text(json.dumps(catalog()), encoding="utf-8")
    (out / "game.json").write_text(json.dumps(json.loads(handle('{"op":"game"}'))["ok"], separators=(",", ":")), encoding="utf-8")
    for kind in STARTERS:  # the page opens with these recordings while Python is loading
        first = "rastrigin" if kind == "landscape" else next(iter(catalog()["presets"][kind]))
        (out / f"start-{kind}.json").write_text(compare(load(first)).to_json(), encoding="utf-8")

    for name in ("pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "pyodide-lock.json"):
        shutil.copy(pyodide / name, out / "py" / name)
    wanted = (ROOT / "scripts" / "stdlib.txt").read_text().split()
    with zipfile.ZipFile(pyodide / "python_stdlib.zip") as library:
        (out / "py" / "stdlib.json").write_text(lines({"path": n, "text": library.read(n).decode()} for n in wanted), encoding="utf-8")
    source = ROOT / "src"
    files = [*sorted((source / "zto" / "lab").rglob("*.py")), source / "zto" / "RandomNumberGenerator.py"]
    records = [{"path": f.relative_to(source).as_posix(), "text": f.read_text(encoding="utf-8")} for f in files]
    (out / "py" / "zto.json").write_text(lines(records), encoding="utf-8")
    for file in sorted(out.rglob("*")):
        if file.is_file():
            print(f"{file.stat().st_size / 1024:9.0f} KB  {file.relative_to(out)}")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
