import click
from rich.console import Console
console = Console()

@click.command(help="Inspect symbol provenance")
@click.argument("symbol")
def cmd_inspect(symbol):
    console.print(f"[bold]Inspect[/] symbol={symbol} (demo)")
