import math
from pathlib import Path
from rich.table import Table
from rich.panel import Panel
from rich.columns import Columns
from rich_console import console

def calculate_unit(size):
    if not isinstance(size, (int, float)) or size <= 0:
        return "0 B"
    units = ("B", "KB", "MB", "GB", "TB")
    i = min(int(math.floor(math.log(size, 1024))), len(units) - 1)
    return f"{round(size / math.pow(1024, i), 2)} {units[i]}"

def show_directory_scanned(dir_path):
    console.print(Panel(f"[bold blue]Directory:[/] {dir_path}", expand=False))
    return dir_path

def show_scan_summary(unreadable, skipped, hash_fails):
    # Creating a simple horizontal layout for stats
    stats = [
        f"[bold red]Errors:[/] {unreadable}",
        f"[bold yellow]Skipped:[/] {skipped}",
        f"[bold magenta]Fails:[/] {hash_fails}"
    ]
    console.print(Panel(Columns(stats), title="Scan Summary", border_style="bright_black"))

def show_total_files_scanned(total_files):
    console.print(f"[bold green]✔ Found {total_files} files total.[/]")

def show_file_extensions(ext_stats):
    if not ext_stats:
        console.print("[dim]No extensions found.[/]")
        return
    
    table = Table(title="Files by Extension", header_style="bold cyan", box=None)
    table.add_column("Extension")
    table.add_column("Count", justify="right")
    
    for ext, count in ext_stats.items():
        table.add_row(ext or "No extension", str(count))
    console.print(table)

def show_largest_files(files, verbose=False):
    if not files:
        console.print("[dim]No files to display.[/]")
        return

    table = Table(title="Largest Files", header_style="bold yellow")
    table.add_column("#", justify="center")
    table.add_column("File Name")
    table.add_column("Size", justify="right", style="green")

    for idx, (file_path, size) in enumerate(files, 1):
        display_name = str(file_path) if verbose else Path(file_path).name
        table.add_row(str(idx), display_name, calculate_unit(size))
    console.print(table)

def show_duplicate_files(files):
  if not files:
    console.print("[dim]No duplicate files found.[/]")
    return

  console.print("\n[bold red]Potential Duplicates Found:[/]")
  for group in files:
    if len(group) > 1:
        # Renders each group as a subtle bulleted list
        paths = "\n ↳ ".join(group)
        console.print(f"[bold]Group:[/]\n ↳ {paths}", style="dim")
