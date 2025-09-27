import click
from rich.console import Console
console = Console()

@click.command(help="Build per-file Logic Maps")
@click.argument("paths", nargs=-1)
def cmd_map(paths):
    console.print(f"[bold]Map[/] for paths={paths}")
