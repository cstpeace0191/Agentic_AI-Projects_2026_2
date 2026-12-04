"""Terminal client for WorkMem. Needs NVIDIA_API_KEY (and optionally NVIDIA_MODEL)."""
from __future__ import annotations

import shlex

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from engine import learn_policy, run_write
from llm import env_credentials
from store import VALID_CONTEXTS, load_state, record_feedback, reset_state

console = Console()


def handle_chat(api_key: str, model: str, context: str, message: str) -> None:
    trace = run_write(api_key, model, context, message)
    console.print(f"[bold magenta]Write trace · {context} · policy v{trace['policy_version']}[/bold magenta]")
    if trace["saved"]:
        for item in trace["saved"]:
            console.print(f"  [green]saved #{item['id']}[/green]  {item['text']}")
    else:
        console.print("  [dim]no memories written[/dim]")
    for ig in trace["filtered"]:
        console.print(f"  [yellow]filtered[/yellow]  {ig['fact']} [dim]({ig['reason']})[/dim]")
    console.print(f"[bold]Assistant:[/bold] {trace['reply']}\n")


def handle_feedback(mem_id: int, label: str, note: str) -> None:
    entry = record_feedback(mem_id, label, note)
    color = "green" if label == "approve" else "red"
    word = "KEEP" if label == "approve" else "DROP"
    console.print(f"[{color}]{word}[/{color}] #{mem_id} ({entry['context']}): \"{entry['memory_text']}\"\n")


def handle_learn(api_key: str, model: str, context: str) -> None:
    res = learn_policy(api_key, model, context)
    console.print(
        Panel(
            f"[dim]v{res['old']['version']}:[/dim] {res['old']['text']}\n\n"
            f"[bold green]v{res['new']['version']}:[/bold green] {res['new']['text']}",
            title=f"Policy updated · {context} · {res['feedback_used']} feedback signals",
            border_style="magenta",
        )
    )


def handle_inspect(context: str | None = None) -> None:
    state = load_state()
    for ctx in [context] if context else VALID_CONTEXTS:
        pol = state["policies"][ctx]
        table = Table(title=f"{ctx.upper()} · policy v{pol['version']}")
        table.add_column("ID", style="cyan", width=4)
        table.add_column("Memory")
        table.add_column("Status", width=10)
        table.add_column("Written under", width=13)
        for m in (m for m in state["memories"] if m["context"] == ctx):
            table.add_row(str(m["id"]), m["text"], m["status"], f"v{m['policy_version']}")
        console.print(f"[bold]Active policy:[/bold] {pol['text']}")
        console.print(table)
        console.print()


def print_help() -> None:
    console.print(
        Panel(
            "  chat <manager|report|client> <message>   send a message and run extraction\n"
            "  keep <id> [note]                          mark a memory as useful\n"
            "  drop <id> [note]                          mark a memory as noise\n"
            "  learn <manager|report|client>             rewrite that scope's policy from feedback\n"
            "  inspect [manager|report|client]           show policies and memories\n"
            "  reset                                     restore v0 policies and clear memory\n"
            "  exit",
            title="WorkMem CLI",
            border_style="magenta",
        )
    )


def main() -> None:
    api_key, model = env_credentials()
    console.print(f"[dim]model: {model}[/dim]")
    print_help()
    while True:
        try:
            raw = console.input("[bold magenta]>[/bold magenta] ").strip()
            if not raw:
                continue
            parts = shlex.split(raw)
            cmd = parts[0].lower()
            if cmd in ("exit", "quit"):
                break
            if cmd == "help":
                print_help()
            elif cmd == "reset":
                reset_state()
                console.print("[yellow]State reset to uniform v0 policies.[/yellow]\n")
            elif cmd == "chat" and len(parts) >= 3 and parts[1].lower() in VALID_CONTEXTS:
                handle_chat(api_key, model, parts[1].lower(), " ".join(parts[2:]))
            elif cmd in ("keep", "approve", "drop", "reject") and len(parts) >= 2:
                label = "approve" if cmd in ("keep", "approve") else "reject"
                handle_feedback(int(parts[1]), label, " ".join(parts[2:]))
            elif cmd == "learn" and len(parts) == 2 and parts[1].lower() in VALID_CONTEXTS:
                handle_learn(api_key, model, parts[1].lower())
            elif cmd == "inspect":
                handle_inspect(parts[1].lower() if len(parts) > 1 else None)
            else:
                console.print("[red]Invalid command. Type 'help'.[/red]\n")
        except (KeyboardInterrupt, EOFError):
            break
        except Exception as e:  # keep the REPL alive on model or input errors
            console.print(f"[red]Error:[/red] {e}\n")


if __name__ == "__main__":
    main()
