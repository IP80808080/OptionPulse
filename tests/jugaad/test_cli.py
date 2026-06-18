"""cli — `op jugaad` renders the table and runs refresh without a DB or SDK."""

from __future__ import annotations

from click.testing import CliRunner

from services.jugaad.cli import main


def test_bare_invocation_shows_status(sandbox):
    res = CliRunner().invoke(main, [])
    assert res.exit_code == 0
    assert "BROKER" in res.output
    assert "kite" in res.output and "angel" in res.output


def test_status_subcommand(sandbox):
    res = CliRunner().invoke(main, ["status"])
    assert res.exit_code == 0
    assert "STATUS" in res.output


def test_refresh_unknown_broker_errors(sandbox):
    res = CliRunner().invoke(main, ["refresh", "nosuchbroker"])
    assert res.exit_code != 0


def test_refresh_kite_disabled_path(sandbox):
    res = CliRunner().invoke(main, ["refresh", "kite"])
    assert res.exit_code == 0
    assert "kite" in res.output


def test_bootstrap_prints_steps(sandbox):
    res = CliRunner().invoke(main, ["bootstrap", "kite"])
    assert res.exit_code == 0
    assert "kite" in res.output
    assert "/run/tokens/kite_token" in res.output


def test_specs_registry_integrity():
    from services.jugaad.specs import BROKER_ORDER, BROKER_SPECS

    assert set(BROKER_ORDER) == set(BROKER_SPECS)
    for spec in BROKER_SPECS.values():
        if spec.is_self_auth:
            assert spec.token_secret is None
        else:
            assert spec.token_secret
