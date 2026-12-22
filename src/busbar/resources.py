"""Find the collector's declarations, in a source checkout or installed."""
from importlib.resources import files
from pathlib import Path


def source_root():
    """Return the source checkout only when running directly from its src tree."""
    root = Path(__file__).resolve().parents[2]
    if (root / "src/busbar/resources.py").resolve() == Path(__file__).resolve() and (root / "pyproject.toml").is_file():
        return root
    return None


def catalogues_file():
    """The declared catalogues: model/data/reference.ttl, the model's own file.
    A wheel carries a copy of it inside the package (pyproject.toml, force-include)."""
    root = source_root()
    if root is not None:
        return root / "model/data/reference.ttl"
    return files("busbar").joinpath("reference.ttl")
