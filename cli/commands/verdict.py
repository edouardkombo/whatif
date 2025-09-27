import click, json
from rich.console import Console
from rich.panel import Panel

console = Console()

@click.command(help="Render consequence-first verdicts")
@click.option("--format", "fmt", type=click.Choice(["cli","json"]), default="cli")
def cmd_verdict(fmt):
    sample = {
        "id": "V-001",
        "severity": "critical",
        "headline": "What if order_id must be unique? -> Then duplicates are inconsistent.",
        "law_ref": "non_contradiction:C:NC-0001",
        "witness": ["src/orders.py:P0001", "docs/spec.md:P1012"]
    }
    if fmt == "json":
        console.print_json(data=sample)
    else:
        console.print(Panel.fit(sample["headline"] + f"\nLaw: {sample['law_ref']}\nWitness: {', '.join(sample['witness'])}"))
