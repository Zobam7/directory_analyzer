from rich.console import Console
console = Console()

def configure_console(is_json: bool):
    """Update the global console instance based on CLI flags."""
    global console
    if is_json:
        # quiet=True stops all console.print() calls from showing up
        # stderr=True ensures that if we DO print, it doesn't mess up piped data
        console.quiet = True