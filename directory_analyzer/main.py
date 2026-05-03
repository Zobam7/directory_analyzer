import os
from pathlib import Path
from scanner import scan_directory
from stats import count_files, count_extensions, find_largest_files
from duplicates import group_files_by_size, hash_file_content
from report import show_directory_scanned, show_file_extensions, show_duplicate_files, show_largest_files, show_total_files_scanned, show_scan_summary, calculate_unit
import logging
import sys
import argparse
from rich_console import console, configure_console
from rich.logging import RichHandler
import json

def list_of_strings(arg):
    return [x.strip() for x in arg.split(',')]

def setups_args():
  parser = argparse.ArgumentParser(description="Directory Scanner")    
  parser.add_argument("dir_path", help="The path to the file or directory")
  parser.add_argument("-v", "--verbose", action="store_true", help="Increase output detail")
  parser.add_argument("-chd", "--check-duplicates", action="store_true", help="Check for duplicates")
  parser.add_argument("-r", "--recursive", action="store_true", help="Scan subdirectories recursively")
  parser.add_argument("-i", "--ignore", type=list_of_strings, help="Comma-separated list to ignore")
  parser.add_argument("-l", "--limit", type=int, default=5, help="Max number of files (default: 5)")
  parser.add_argument("-t", "--top-ext", type=int, default=10, help="Max number of extensions (default: 10)")
  parser.add_argument("-m", "--max-depth", type=int, default=3, help="Max depth to scan subdirectories (default: 3)")
  parser.add_argument("--json", action="store_true", help="Output results in JSON format")
  args = parser.parse_args()
  
  return args

def run_scanner_module(path, scan_subdirectories, ignore_pattern=None, max_depth=3):
  files, no_of_error_files = scan_directory(path, scan_subdirectories=scan_subdirectories, ignore_pattern=ignore_pattern, max_depth=max_depth)
  return files, no_of_error_files

def run_stats_module(files, limit, show_top_extensions):
  no_of_files = count_files(files)
  files_extension = count_extensions(files, show_top_extensions)
  largest_files = find_largest_files(files, limit)
  
  return no_of_files, files_extension, largest_files

def run_duplicates_module(files, check_duplicates):
  files_with_sizes = group_files_by_size(files)
  duplicate_files, stats = hash_file_content(files_with_sizes, check_duplicates)
  
  return duplicate_files, stats

def run_report_module(dir, ext_stats, largest_files, duplicate_files, no_of_files, no_of_error_files, stats, verbose):
  show_directory_scanned(dir)
  show_total_files_scanned(no_of_files)
  show_file_extensions(ext_stats)
  show_largest_files(largest_files, verbose)
  show_duplicate_files(duplicate_files)
  show_scan_summary(no_of_error_files, stats['skipped'], stats['failures'])
  


def main():
  
  args = setups_args()
  configure_console(args.json)
  
  log_level = logging.DEBUG if args.verbose else logging.INFO
  logging.basicConfig(
      level=log_level,
      format="%(message)s",
      datefmt="[%X]",
      handlers=[
          RichHandler(console=console, rich_tracebacks=True, markup=True),
          logging.FileHandler("app.log")
      ]
  )
  
  logger = logging.getLogger(__name__)
  
  path = args.dir_path.strip("").strip("'")
  
  if not os.path.exists(path):
    console.print(f"[bold red]Error:[/] The path '{path}' does not exist.")
    sys.exit(1)
    
  if not os.path.isdir(path):
    console.print(f"[bold red]Error:[/] '{path}' is a file. Please provide a directory.")
    sys.exit(1)

  try:
    with console.status("[bold green]Scanning directory...") as status:
      scanned_files, no_of_error_files = run_scanner_module(path, scan_subdirectories=args.recursive, ignore_pattern=args.ignore, max_depth=args.max_depth)
      
      if not scanned_files:
          console.print("[bold red]No files found.[/]")
          return

      status.update("[bold cyan]Analyzing stats...")
      no_of_files, files_extension, largest_files = run_stats_module(scanned_files, limit=args.limit, show_top_extensions=args.top_ext)

      status.update("[bold magenta]Checking for duplicates (this may take a while)...")
      duplicate_files, dup_stats = run_duplicates_module(scanned_files, check_duplicates=args.check_duplicates)
      
    if args.json: 
      results = {
        "scan_metadata": {
          "directory": path,
          "total_files": no_of_files,
          "scan_summary": {
            "errors": no_of_error_files,
            "skipped": dup_stats['skipped'],
            "hash_failures": dup_stats['failures']
          }
        },
        "extension_stats": {
          ext: count for ext, count in files_extension.items()
        },
        "largest_files": [{
            "rank": idx,
            "path": str(file_path) if args.verbose else Path(file_path).name,
            "size_bytes": size,
            "size_human": calculate_unit(size)
          }
          for idx, (file_path, size) in enumerate(largest_files, 1)
        ],
        "duplicate_groups": [
          {
            "count": len(file_group),
            "files": [str(file) for file in file_group]
          }
          for file_group in duplicate_files
        ]
      }
      print(json.dumps(results, indent=2))
    else:
      show_directory_scanned(path)
      show_total_files_scanned(no_of_files)
      show_file_extensions(files_extension)
      show_largest_files(largest_files, verbose=args.verbose)
      show_duplicate_files(duplicate_files)
      show_scan_summary(no_of_error_files, dup_stats['skipped'], dup_stats['failures'])

  except KeyboardInterrupt:
      console.print("\n[bold red]Interrupted by user. Exiting...[/]")
  except Exception as e:
      logger.critical("Crash in main", exc_info=True)
      console.print(f"\n[bold white on red] CRITICAL ERROR [/] Check [bold]app.log[/] for details.")
  finally:
      console.print("\n[dim]Thank you for using the Directory Scanner.[/]")

if __name__ == "__main__":
  main()
