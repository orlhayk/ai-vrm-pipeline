"""Render the four Tripo meshes on the same gray background."""
import importlib
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))

reference = importlib.import_module("33_render")
reference.VIEWS += (("真上", 0, 90),)
out = Path(__file__).resolve().parents[1] / "out/38_粘土_髪"
index = int(sys.argv[sys.argv.index("--") + 1])
reference.main(out / "tripo" / f"髪_{index}.glb", out / "灰色" / str(index))
