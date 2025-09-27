import click
from rich.console import Console
from .commands.scan import cmd_scan
from .commands.map import cmd_map
from .commands.merge import cmd_merge
from .commands.check import cmd_check
from .commands.verdict import cmd_verdict
from .commands.inspect_cmd import cmd_inspect

console = Console()

@click.group(help="whatif CLI")
def main():
    pass

main.add_command(cmd_scan, name="scan")
main.add_command(cmd_map, name="map")
main.add_command(cmd_merge, name="merge")
main.add_command(cmd_check, name="check")
main.add_command(cmd_verdict, name="verdict")
main.add_command(cmd_inspect, name="inspect")
