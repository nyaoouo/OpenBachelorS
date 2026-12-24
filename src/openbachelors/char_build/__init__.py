"""charBuild 干员养成."""
from ..registry import Registry
from .base import ModuleMissions


def _module_missions():
    # Imported at call time: the entries import equipment, which reads this registry.
    from . import uniequip_002_doberm

    return (uniequip_002_doberm.ENTRY,)


MODULE_MISSIONS: Registry[ModuleMissions] = Registry("module-missions", _module_missions)
