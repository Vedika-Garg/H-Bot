import ast
from pathlib import Path

def test_seed_has_28_doctors():
    source = Path(__file__).resolve().parents[1] / "data" / "seed.py"
    tree = ast.parse(source.read_text())
    doctors = next(node.value for node in tree.body if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "DOCTORS" for t in node.targets))
    assert len(doctors.elts) == 28
