"""ResQ-Fraud CLI entrypoint."""

from __future__ import annotations

import typer
from rich.console import Console

app = typer.Typer(name="resqfraud", help="ResQ-Fraud: Quantum-classical fraud detection & Advantage Audit CLI.")
console = Console()


@app.command()
def info() -> None:
    """Print package version and workspace status."""
    from resqfraud import __version__
    console.print(f"[bold green]ResQ-Fraud[/bold green] v{__version__}")


@app.command()
def train(config: str = "configs/default.yaml", dataset: str | None = None) -> None:
    """Train classical front, calibrator, encoder, topology, quantum head, and run Advantage Audit."""
    from resqfraud.pipeline import run_train_and_audit
    res = run_train_and_audit(config, dataset=dataset)
    console.print(f"[bold green]Complete:[/bold green] {res['verdict']} — {res['summary']}")


@app.command()
def audit(config: str = "configs/default.yaml", dataset: str | None = None) -> None:
    """Run Advantage Audit A1-A6 and emit audit.json + audit_report.html."""
    from resqfraud.pipeline import run_train_and_audit
    res = run_train_and_audit(config, dataset=dataset)
    console.print(f"[bold cyan]Audit Verdict:[/bold cyan] {res['verdict']} — {res['summary']}")


@app.command("eval")
def evaluate(
    config: str = "configs/default.yaml",
    arms: str = "A-F",
    seeds: int = 10,
    dataset: str | None = None,
) -> None:
    """Run matched-budget evaluation across arms A-F."""
    from resqfraud.pipeline import run_eval_harness
    df = run_eval_harness(config, seeds_count=seeds, dataset=dataset)
    console.print(f"[bold green]Evaluated {len(df)} metric rows across {arms} ({seeds} seeds).[/bold green]")


@app.command()
def report(config: str = "configs/default.yaml") -> None:
    """Verify generated HTML audit report and evaluation summary."""
    from pathlib import Path
    if Path("reports/audit_report.html").exists():
        console.print("[green]Report ready:[/green] reports/audit_report.html")
    else:
        console.print("[yellow]Run `resqfraud train` first to generate reports/audit_report.html.[/yellow]")


if __name__ == "__main__":
    app()
