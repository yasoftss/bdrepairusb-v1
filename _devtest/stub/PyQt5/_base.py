"""Modulo Qt simulado: cualquier atributo devuelve una clase falsa usable."""


class _Any(type):
    def __getattr__(cls, name):
        return _Any(name, (object,), {})

    def __call__(cls, *a, **k):
        return super().__call__()

    def __or__(cls, other):
        return cls

    def __ror__(cls, other):
        return cls


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return _Any(name, (object,), {})


class _Fake:
    def __init__(self, *a, **k):
        pass

    def __getattr__(self, name):
        return _Fake()

    def __call__(self, *a, **k):
        return _Fake()


def make(name):
    return _Any(name, (object,), {})


Qt = type("Qt", (object,), {})
for _n in ("Vertical", "Horizontal", "AlignCenter", "AlignLeft", "AlignRight",
           "ToolButtonTextOnly", "Window", "black", "white"):
    setattr(Qt, _n, _n)


class QWidget:
    def __init__(self, *a, **k):
        pass

    def __getattr__(self, name):
        return _Fake()


def __getattr_missing__(name):
    raise AttributeError(name)
