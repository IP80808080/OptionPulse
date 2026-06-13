"""Listmonk email delivery — founder digest, paid alerts, trial digest (P3.2).

Templates are rendered with the stdlib ``string.Template`` (``$placeholder``) rather
than Jinja2 — Jinja2 is not in the delivery CI image, and this keeps the package
import/collection-safe and dependency-free (same stdlib-only philosophy as the
ingestion scrapers). ``safe_substitute`` is used so a missing field renders blank
instead of raising.
"""

from __future__ import annotations

from pathlib import Path
from string import Template

# repo_root/templates/email  (parents[3] == repo root from this file)
TEMPLATES_DIR = Path(__file__).resolve().parents[3] / "templates" / "email"


def render(template_name: str, mapping: dict, templates_dir: Path | None = None) -> str:
    """Read templates/email/<template_name> and $-substitute mapping into it."""
    base = templates_dir or TEMPLATES_DIR
    raw = (base / template_name).read_text()
    return Template(raw).safe_substitute(mapping)
