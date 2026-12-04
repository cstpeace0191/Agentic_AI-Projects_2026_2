"""Run the WorkMem benchmark from the terminal. Needs NVIDIA_API_KEY (and optionally NVIDIA_MODEL)."""
from rich.console import Console
from rich.table import Table

from bench import BASELINE, LEARNED, run_benchmark
from llm import env_credentials
from store import save_benchmark

console = Console()


def main() -> None:
    api_key, model = env_credentials()
    result = run_benchmark(api_key, model, progress=lambda f, t: console.print(f"[dim]{f:4.0%}  {t}[/dim]"))
    save_benchmark(result)

    for ctx, pol in result["learned_policies"].items():
        console.print(f"[bold magenta]Learned policy ({ctx}):[/bold magenta] {pol}\n")

    n = result["n_cases"]
    table = Table(title=f"WorkMem benchmark · {n} held-out turns · {model}")
    table.add_column("Method", style="bold")
    table.add_column("Target retention", justify="right")
    table.add_column("Distractor rejection", justify="right")
    table.add_column("Memories stored", justify="right")
    for mode in (BASELINE, LEARNED):
        m = result["metrics"][mode]
        table.add_row(
            mode,
            f"{round(m['target_retention'] * n)}/{n} ({m['target_retention']:.0%})",
            f"{round(m['distractor_rejection'] * n)}/{n} ({m['distractor_rejection']:.0%})",
            str(m["memories_stored"]),
        )
    console.print(table)
    console.print("[dim]Saved to data/state.json; the app's Benchmark tab shows the same run.[/dim]")


if __name__ == "__main__":
    main()
