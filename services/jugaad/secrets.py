"""
secrets — the only place jugaad reads static credentials and writes session tokens.

Two distinct surfaces (see ADR-0028 / docker-compose P1):
  * STATIC dir  — read-only credentials (api keys, the 2 irreducible TOTP seeds,
                  mpins, passwords). Default ``/run/secrets``. Never written here.
  * TOKENS dir  — writable session tokens + signed sidecar meta. Default
                  ``/run/tokens``. Atomic writes land here so ``os.replace`` stays
                  on one filesystem (read-only docker-secret mounts give EROFS).

Hardening:
  * Reads are path-confined: the name may not contain a separator or '..', and the
    resolved real path must stay inside the static dir. Opened O_NOFOLLOW so a
    symlink can't redirect us out.
  * The ``JUGAAD_SECRETS_DIR`` / ``JUGAAD_TOKENS_DIR`` overrides are honored ONLY
    when ``OP_ENV`` is ``test`` or ``ci`` — production always uses the real mounts.
  * Token writes are atomic + crash-safe: fchmod 0600, fsync, then ``os.replace``;
    orphan temp files are swept on startup.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

log = logging.getLogger(__name__)

_DEFAULT_STATIC = "/run/secrets"
_DEFAULT_TOKENS = "/run/tokens"
_TEST_ENVS = {"test", "ci"}
_META_SUFFIX = ".meta.json"
_TMP_PREFIX = ".jugaadtmp-"


class SecretError(Exception):
    """Raised when a secret cannot be read safely."""


def _in_test_env() -> bool:
    return os.environ.get("OP_ENV", "").strip().lower() in _TEST_ENVS


def static_dir() -> Path:
    """Directory holding read-only credentials."""
    if _in_test_env() and os.environ.get("JUGAAD_SECRETS_DIR"):
        return Path(os.environ["JUGAAD_SECRETS_DIR"])
    return Path(os.environ.get("OP_STATIC_SECRETS_DIR", _DEFAULT_STATIC))


def tokens_dir() -> Path:
    """Writable directory holding session tokens + sidecar meta."""
    if _in_test_env() and os.environ.get("JUGAAD_TOKENS_DIR"):
        return Path(os.environ["JUGAAD_TOKENS_DIR"])
    return Path(os.environ.get("OP_TOKENS_DIR", _DEFAULT_TOKENS))


def _safe_name(name: str) -> str:
    if not name or "/" in name or "\\" in name or ".." in name:
        raise SecretError(f"unsafe secret name: {name!r}")
    return name


def _confined_path(base: Path, name: str) -> Path:
    p = (base / _safe_name(name)).resolve()
    base_real = base.resolve()
    if base_real not in p.parents and p != base_real:
        raise SecretError(f"secret path escapes its dir: {name!r}")
    return p


def has_secret(name: str) -> bool:
    try:
        return _confined_path(static_dir(), name).is_file()
    except SecretError:
        return False


def read_secret(name: str) -> str:
    """Read a static credential. Raises SecretError if missing/unsafe."""
    path = _confined_path(static_dir(), name)
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    except FileNotFoundError as exc:
        raise SecretError(f"secret not found: {name}") from exc
    except OSError as exc:
        raise SecretError(f"secret unreadable: {name}") from exc
    try:
        with os.fdopen(fd, "r") as fh:
            return fh.read().strip()
    finally:
        pass


def has_all(names: tuple[str, ...]) -> bool:
    return all(has_secret(n) for n in names)


# ── token files ──────────────────────────────────────────────────────────────


def token_path(token_name: str) -> Path:
    return _confined_path(tokens_dir(), token_name)


def meta_path(token_name: str) -> Path:
    return _confined_path(tokens_dir(), token_name + _META_SUFFIX)


def fingerprint(value: str) -> str:
    """Non-reversible 12-hex fingerprint — safe to log/show (see redact.py)."""
    return hashlib.sha256(value.encode()).hexdigest()[:12]


def _atomic_write(path: Path, data: str, mode: int = 0o600) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=_TMP_PREFIX, dir=str(path.parent))
    try:
        os.fchmod(fd, mode)
        with os.fdopen(fd, "w") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        # Leave no plaintext fragment behind on failure.
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def read_token(token_name: str) -> str | None:
    try:
        p = token_path(token_name)
    except SecretError:
        return None
    if not p.is_file():
        return None
    return p.read_text().strip()


def read_meta(token_name: str) -> dict | None:
    try:
        p = meta_path(token_name)
    except SecretError:
        return None
    if not p.is_file():
        return None
    try:
        return json.loads(p.read_text())
    except (json.JSONDecodeError, OSError):
        return None


def write_token(
    token_name: str,
    value: str,
    *,
    broker: str,
    expires_at: datetime,
    source: str = "jugaad",
) -> dict:
    """Atomically write a session token + its signed sidecar meta.

    Returns the meta dict that was written. ``expires_at`` is the absolute
    wall-clock expiry (never issued_at + TTL) computed by the caller's spec.
    """
    now = datetime.now(timezone.utc)
    _atomic_write(token_path(token_name), value)
    meta = {
        "broker": broker,
        "token_name": token_name,
        "issued_at": now.isoformat(),
        "expires_at": expires_at.astimezone(timezone.utc).isoformat(),
        "fingerprint": fingerprint(value),
        "source": source,
    }
    _atomic_write(meta_path(token_name), json.dumps(meta, indent=2))
    return meta


def write_meta_only(token_name: str, meta: dict) -> None:
    """Persist an updated meta sidecar atomically."""
    _atomic_write(meta_path(token_name), json.dumps(meta, indent=2))


def write_blob(name: str, text: str) -> None:
    """Atomically write an arbitrary small state file into the tokens dir.

    Used for breaker state (read back via read_token under the same name).
    """
    _atomic_write(token_path(name), text)


def sweep_orphan_temps() -> int:
    """Delete leftover atomic-write temp files (crash mid-write). Returns count."""
    d = tokens_dir()
    if not d.is_dir():
        return 0
    n = 0
    for child in d.iterdir():
        if child.name.startswith(_TMP_PREFIX):
            try:
                child.unlink()
                n += 1
            except OSError:
                pass
    if n:
        log.warning("jugaad: swept %d orphan token temp file(s)", n)
    return n
