"""
Vendor configuration loader.

Reads DATA_VENDOR from environment and config/data_vendors.yml.
The active_vendor() function is the single source of truth for
which vendor is selected at runtime.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

_VALID_VENDORS = frozenset({"free_stack", "polygon_paid", "databento", "intrinio"})

# Path relative to repo root
_CONFIG_PATH = Path(__file__).parent.parent.parent.parent / "config" / "data_vendors.yml"


def active_vendor() -> str:
    """Return the active DATA_VENDOR. Defaults to 'free_stack' if unset."""
    vendor = os.environ.get("DATA_VENDOR", "free_stack").strip()
    if vendor not in _VALID_VENDORS:
        raise ValueError(
            f"DATA_VENDOR={vendor!r} is not valid. "
            f"Valid values: {sorted(_VALID_VENDORS)}"
        )
    return vendor


def load_vendor_config() -> dict[str, Any]:
    """
    Load the full vendor configuration from data_vendors.yml.
    Returns the section for the active vendor merged with top-level meta.
    """
    try:
        import yaml  # optional dep; only needed at config-load time
    except ImportError:
        return {}

    if not _CONFIG_PATH.exists():
        return {}

    with _CONFIG_PATH.open() as f:
        raw: dict[str, Any] = yaml.safe_load(f) or {}

    vendor = active_vendor()
    return {"vendor": vendor, **raw.get(vendor, {})}
