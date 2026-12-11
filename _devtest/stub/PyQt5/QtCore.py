"""QtCore simulado."""
from ._base import _Any, _Fake


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return _Any(name, (object,), {})


class Qt:
    Vertical = "Vertical"
    Horizontal = "Horizontal"
    AlignCenter = "AlignCenter"
    AlignLeft = "AlignLeft"
    AlignRight = "AlignRight"
    ToolButtonTextOnly = "ToolButtonTextOnly"
