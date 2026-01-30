"""Console printer utility using Rich for formatted terminal output."""
from datetime import datetime
from typing import Optional

try:
    from rich.console import Console
    from rich.markdown import Markdown
    from rich.panel import Panel
    from rich.text import Text
    RICH_AVAILABLE = True
except ImportError:
    RICH_AVAILABLE = False


class ConsolePrinter:
    """Utility for printing formatted output to the terminal using Rich."""

    def __init__(self):
        if RICH_AVAILABLE:
            self.console = Console()
        else:
            self.console = None

    def _timestamp(self) -> str:
        """Get current timestamp."""
        return datetime.now().strftime('%H:%M:%S')

    def _print_plain(self, prefix: str, message: str):
        """Fallback plain text printing."""
        print(f"{self._timestamp()} [{prefix}] {message}")

    def print_system(self, message: str):
        """Print a system message."""
        if self.console:
            ts = Text(f"{self._timestamp()} ", style="dim")
            tag = Text("[SYS] ", style="bold blue")
            msg = Text(message)
            self.console.print(ts + tag + msg)
        else:
            self._print_plain("SYS", message)

    def print_action(self, message: str):
        """Print an action message."""
        if self.console:
            ts = Text(f"{self._timestamp()} ", style="dim")
            tag = Text("[ACT] ", style="bold green")
            msg = Text(message)
            self.console.print(ts + tag + msg)
        else:
            self._print_plain("ACT", message)

    def print_thought(self, message: str, use_markdown: bool = True):
        """Print a thought/thinking message with optional markdown rendering."""
        if self.console:
            ts = Text(f"{self._timestamp()} ", style="dim")
            tag = Text("[THK] ", style="bold magenta")
            self.console.print(ts + tag)
            if use_markdown and message.strip():
                md = Markdown(message)
                self.console.print(Panel(md, border_style="magenta", padding=(0, 1)))
            else:
                self.console.print(f"  {message}", style="magenta")
        else:
            self._print_plain("THK", message)

    def print_observation(self, message: str, use_markdown: bool = True):
        """Print an observation/response message with optional markdown rendering."""
        if self.console:
            ts = Text(f"{self._timestamp()} ", style="dim")
            tag = Text("[OBS] ", style="bold cyan")
            self.console.print(ts + tag)
            if use_markdown and message.strip():
                md = Markdown(message)
                self.console.print(Panel(md, border_style="cyan", padding=(0, 1)))
            else:
                self.console.print(f"  {message}", style="cyan")
        else:
            self._print_plain("OBS", message)

    def print_error(self, message: str):
        """Print an error message."""
        if self.console:
            ts = Text(f"{self._timestamp()} ", style="dim")
            tag = Text("[ERR] ", style="bold red")
            msg = Text(message, style="red")
            self.console.print(ts + tag + msg)
        else:
            self._print_plain("ERR", message)


# Global instance for easy access
console = ConsolePrinter()
