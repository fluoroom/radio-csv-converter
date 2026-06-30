"""
Radio format registry.

Each format module decorates its class with @register.
Importing this package auto-loads all format modules.
"""

from __future__ import annotations
from typing import Dict, Type
from radios.base import RadioFormat

REGISTRY: Dict[str, Type[RadioFormat]] = {}


def register(cls: Type[RadioFormat]) -> Type[RadioFormat]:
    """Decorator: register a RadioFormat subclass by its FORMAT_ID."""
    if not cls.FORMAT_ID:
        raise ValueError(f"{cls.__name__} must define FORMAT_ID")
    REGISTRY[cls.FORMAT_ID] = cls
    return cls


# Auto-import all format modules so their @register decorators fire.
import importlib, pkgutil, pathlib

_pkg_dir = pathlib.Path(__file__).parent
for _mod_info in pkgutil.iter_modules([str(_pkg_dir)]):
    if _mod_info.name not in ("base", "__init__"):
        importlib.import_module(f"radios.{_mod_info.name}")
