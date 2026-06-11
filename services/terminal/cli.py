import click

from services.terminal.dashboard import FounderDashboard


@click.command()
@click.option("--symbol", default="NIFTY", help="Primary symbol for OI heatmap")
@click.option("--signals", default=20, help="Number of signals to show in feed")
def main(symbol: str, signals: int) -> None:
    FounderDashboard(primary_symbol=symbol, signal_count=signals).run()


if __name__ == "__main__":
    main()
