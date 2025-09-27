def compose_cli(verdicts: list[dict]) -> str:
    lines = []
    for v in verdicts:
        lines.append(f"{v['severity'].upper()}: {v['headline']}\n - Law: {v.get('law_ref','')}\n - Witness: {', '.join(v.get('witness',[]))}\n")
    return "\n".join(lines)
