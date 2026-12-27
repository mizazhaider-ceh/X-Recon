"""The AI chat in the terminal. It uses the same provider as the web dashboard."""

import asyncio
import re
import sys

from rich.console import Console, Group
from rich.markdown import Markdown
from rich.markup import escape
from rich.panel import Panel
from rich.syntax import Syntax
from rich.theme import Theme

from server.ai import SYSTEM_PROMPT, AiClient, AiError
from server.settings import Settings

console = Console(theme=Theme({
    "markdown.h1": "bold bright_cyan",
    "markdown.h2": "bold cyan",
    "markdown.bold": "bold bright_white",
    "markdown.italic": "italic yellow",
    "markdown.link": "bold bright_yellow underline",
}))

_COMMAND = "Command:"
_KEPT_MESSAGES = 30


def render_response(text: str) -> Group:
    """Markdown, with each `Command:` line in a block of its own."""
    text = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]|[\x00-\x08\x0b-\x1f\x7f-\x9f]", "", text)
    parts, lines = [], []
    for line in text.split("\n"):
        if line.strip().startswith(_COMMAND):
            if lines:
                parts.append(Markdown("\n".join(lines)))
                lines = []
            command = line.strip()[len(_COMMAND):].strip().strip("`")
            parts.append(Panel(Syntax(command, "bash", theme="monokai", word_wrap=True), border_style="dim white", expand=False))
        else:
            lines.append(line)
    if lines:
        parts.append(Markdown("\n".join(lines)))
    return Group(*parts)


async def _answer(client: AiClient, messages: list[dict]) -> str:
    return "".join([piece async for piece in client.stream(messages)])


def run_ai_assistant(settings: Settings | None = None) -> int:
    settings = settings or Settings()
    status = settings.public()
    provider = next((provider for provider in status["providers"] if provider["id"] == settings.provider), None)
    if provider is None or not provider["ready"] or not settings.model:
        console.print("\n[bold yellow]The AI chat is not set up yet.[/bold yellow]")
        console.print("Run [bold cyan]python setup_ai.py[/bold cyan] to choose a provider. Ollama on your own computer needs no key.")
        return 1

    client = AiClient(settings)
    history = []
    console.print(f"\n[green]X-AI is ready: {provider['name']}, {escape(settings.model)}[/green]", highlight=False)
    if not provider["local"]:
        console.print(f"[yellow]What you paste here goes to {provider['name']}.[/yellow]")
    console.print("[dim]It cannot see your scans. Type 'exit' to return to the menu.[/dim]")
    while True:
        question = console.input("\n[bold cyan]You > [/bold cyan]").strip()
        if question.lower() in ("exit", "quit"):
            return 0
        if not question:
            continue
        messages = [{"role": "system", "content": SYSTEM_PROMPT}, *history[-_KEPT_MESSAGES:], {"role": "user", "content": question}]
        try:
            with console.status("[bold magenta]X-AI is thinking...[/bold magenta]"):
                answer = asyncio.run(_answer(client, messages))
        except AiError as error:
            console.print(f"[bold red][!][/bold red] {escape(str(error))}", highlight=False)
            continue
        history += [{"role": "user", "content": question}, {"role": "assistant", "content": answer}]
        console.print(Panel(render_response(answer), title="[bold green]X-AI[/bold green]", title_align="left", border_style="green", padding=(1, 2)))


if __name__ == "__main__":
    sys.exit(run_ai_assistant())
