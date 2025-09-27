import click
from rich.console import Console
console = Console()

@click.command(help="Run law checks: identity, non_contradiction, excluded_middle")
@click.option("--laws", default="identity,non_contradiction,excluded_middle")
def cmd_check(laws):
    console.print(f"[bold]Check[/] laws={laws}")
