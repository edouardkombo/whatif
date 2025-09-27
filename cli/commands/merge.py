import click
from rich.console import Console
console = Console()

@click.command(help="Merge logic maps and resolve aliases")
@click.argument("paths", nargs=-1)
@click.option("--scope", default="project")
def cmd_merge(paths, scope):
    console.print(f"[bold]Merge[/] for {paths} scope={scope}")
