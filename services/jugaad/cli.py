"""
cli — `op jugaad` command group.

  op jugaad                 → status table (default)
  op jugaad status          → status table
  op jugaad refresh [broker] [--force]
  op jugaad bootstrap <broker>   → one-time setup instructions
  op jugaad daemon          → run the always-on refresher
"""

from __future__ import annotations

import asyncio

import click

from .manager import TokenManager
from .redact import install_redaction
from .specs import BROKER_SPECS


def _manager() -> TokenManager:
    install_redaction()
    return TokenManager()


@click.group(invoke_without_command=True)
@click.pass_context
def main(ctx: click.Context) -> None:
    """Jugaadu broker-token manager."""
    if ctx.invoked_subcommand is None:
        ctx.invoke(status)


@main.command()
def status() -> None:
    """Show time-to-expiry for every broker."""
    mgr = _manager()
    click.echo(mgr.status_table(color=True))


@main.command()
@click.argument("broker", required=False)
@click.option("--force", is_flag=True, help="Bypass the circuit breaker / backoff.")
def refresh(broker: str | None, force: bool) -> None:
    """Refresh one broker, or all due AUTO-tier brokers if none given."""
    mgr = _manager()
    if broker:
        if broker not in BROKER_SPECS:
            raise click.BadParameter(f"unknown broker '{broker}' ({', '.join(BROKER_SPECS)})")
        res = asyncio.run(mgr.refresh(broker, force=force))
        _print_result(broker, res)
    else:
        results = asyncio.run(mgr.refresh_due())
        if not results:
            click.echo("nothing due.")
        for b, res in results:
            _print_result(b, res)
    click.echo()
    click.echo(mgr.status_table(color=True))


def _print_result(broker: str, res) -> None:
    mark = click.style("✓", fg="green") if res.ok else click.style("·", fg="yellow")
    click.echo(f"{mark} {broker}: {res.detail}")


@main.command()
@click.argument("broker", type=click.Choice(sorted(BROKER_SPECS)))
def bootstrap(broker: str) -> None:
    """Print one-time setup steps for a broker (first token / credentials)."""
    spec = BROKER_SPECS[broker]
    click.echo(f"Bootstrap: {broker}  (tier={spec.tier.value}, class={spec.broker_class.value})")
    click.echo(f"  note: {spec.note}")
    click.echo(f"  needs in /run/secrets: {', '.join(spec.reads_secrets) or '—'}")
    if spec.is_file_token:
        click.echo(f"  writes token: /run/tokens/{spec.token_secret}")
    if spec.headless_gated:
        click.echo("  headless mint is OFF by default (PRB-008); paste the daily token, or")
        click.echo("  set KITE_HEADLESS_LOGIN_ENABLED=true after a ToS review.")
    click.echo("  See API_KEYS_SETUP.local.md §1 for the exact portal steps.")


@main.command()
def daemon() -> None:
    """Run the always-on refresher daemon (06:15 refresh + 06:30 digest IST)."""
    from .daemon import JugaadDaemon

    asyncio.run(JugaadDaemon().run())


if __name__ == "__main__":
    main()
