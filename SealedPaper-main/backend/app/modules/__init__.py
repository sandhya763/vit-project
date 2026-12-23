"""Drop-in feature modules.

Create `app/modules/<name>/__init__.py` exposing `router` (an APIRouter). It is
mounted under /api/v1 automatically. An optional `setup(app)` function runs at
startup, for example to set dependency overrides. A `models.py` file in the module
is imported so that Alembic sees its tables.
"""

import importlib
import pkgutil


def _names() -> list[str]:
    return sorted(m.name for m in pkgutil.iter_modules(__path__) if m.ispkg)


def _load() -> list:
    return [importlib.import_module(f"{__name__}.{name}") for name in _names()]


def discover_routers() -> list:
    return [m.router for m in _load() if hasattr(m, "router")]


def setup_modules(app) -> None:
    for module in _load():
        if hasattr(module, "setup"):
            module.setup(app)


def import_module_models() -> None:
    for name in _names():
        target = f"{__name__}.{name}.models"
        try:
            importlib.import_module(target)
        except ModuleNotFoundError as exc:
            if exc.name != target:
                raise
