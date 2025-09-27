import json
from pathlib import Path
import click
from rich.console import Console
from whatif_core.verdicts.whatif_engine import infer_consequences_for_scenario

console = Console()

@click.command(help="Ask a realistic What-If scenario against a saved folder summary JSON.")
@click.argument("scenario", type=str)
@click.option("--summary", "summary_path", type=click.Path(exists=True, dir_okay=False), required=True, help="Path to folder summary JSON (.whatif/summaries/...)")
@click.option("--format", "fmt", type=click.Choice(["cli","json"]), default="cli")
def cmd_scenario(scenario, summary_path, fmt):
    data = json.loads(Path(summary_path).read_text(encoding="utf-8"))
    props = data.get("propositions", [])
    verdicts = infer_consequences_for_scenario(props, scenario)
    if fmt == "json":
        console.print_json(data=verdicts)
    else:
        console.print(f"[bold]What if[/] {scenario}")
        for v in verdicts:
            console.print(f"- [{v['severity'].upper()}] {v['headline']}  (law: {v['law_ref']})")

