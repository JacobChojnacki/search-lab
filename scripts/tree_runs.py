"""Record the trainings that the Optimizers tab plays, so that they start at once, without Python.

    python scripts/tree_runs.py
"""
import json
import sys

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from zto.lab.lineage import recordings  # noqa: E402

if __name__ == "__main__":
    data = recordings()
    for key, h in data["hills"].items():
        print(f"{key:11} slice holds {100 * h['share']:.0f}% of the movement, true loss sits {h['gap'] / 10:.0f}% of the height from the sheet")
    target = ROOT / "src" / "zto" / "lab" / "web" / "tree.json"
    target.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    print(target, target.stat().st_size // 1024, "KB")
