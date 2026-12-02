"""Write docs/steps.svg (every dance's steps on one page) and images/<dance>.svg
(each dance ready to start, for the control panel's list).

    python tools/draw.py
"""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("drawing", ROOT / "drawing.py")
drawing = importlib.util.module_from_spec(spec)
spec.loader.exec_module(drawing)

if __name__ == "__main__":
    (ROOT / "docs").mkdir(exist_ok=True)
    (ROOT / "docs" / "steps.svg").write_text(drawing.sheet(), encoding="utf-8")
    (ROOT / "images").mkdir(exist_ok=True)
    for dance_id in drawing.DANCES:
        (ROOT / "images" / f"{dance_id}.svg").write_text(drawing.frame(dance_id, -1), encoding="utf-8")
    print("docs/steps.svg, images/*.svg")
