"""Find the collector's bundled declarations, installed or in a source checkout."""
from importlib.resources import files
from pathlib import Path


def source_root():
    """Return the source checkout only when running directly from its src tree."""
    root = Path(__file__).resolve().parents[2]
    if (root / "src/busbar/resources.py").resolve() == Path(__file__).resolve() and (root / "pyproject.toml").is_file():
        return root
    return None


def catalogues_file():
    """The declared catalogues, shipped inside the package."""
    return files("busbar").joinpath("catalogues.ttl")
