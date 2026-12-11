"""QtWidgets simulado."""
from ._base import _Any


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return _Any(name, (object,), {})
