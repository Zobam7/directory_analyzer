# Directory Analyzer

A fast, terminal-friendly CLI for analyzing directories — counts files, ranks by size, detects duplicates, and summarizes extension distribution.

Built with a two-phase hashing pipeline (partial → full SHA-256) and optional multithreaded execution to avoid unnecessary I/O on large trees.

---

## Features

- Recursive directory scanning with configurable depth
- File extension breakdown with top-N filtering
- Largest files ranking
- Duplicate detection via size grouping → partial hash → full SHA-256
- JSON output mode for piping into other tools
- Rich terminal UI with progress bars and formatted tables
- Structured logging to `app.log` with optional verbose mode

---

## Installation

**Requirements:** Python 3.10+

```bash
git clone https://github.com/your-username/direcotry_analyzer.git
cd direcotry_analyzer
pip install rich
```

No other dependencies. The standard library covers `hashlib`, `pathlib`, `argparse`, `heapq`, `logging`, and `concurrent.futures`.

---

## Usage

```bash
python main.py <directory> [options]
```

### Options

| Flag                         | Description                             | Default |
| ---------------------------- | --------------------------------------- | ------- |
| `-r`, `--recursive`          | Scan subdirectories                     | off     |
| `-m`, `--max-depth`          | Max recursion depth                     | `3`     |
| `-chd`, `--check-duplicates` | Run duplicate detection                 | off     |
| `-l`, `--limit`              | Number of largest files to show         | `5`     |
| `-t`, `--top-ext`            | Number of top extensions to show        | `10`    |
| `-i`, `--ignore`             | Comma-separated glob patterns to ignore | —       |
| `-v`, `--verbose`            | Show full file paths + debug logs       | off     |
| `--json`                     | Output results as JSON (suppresses UI)  | off     |

### Examples

```bash
# Basic scan
python main.py ~/Documents

# Recursive scan, check for duplicates, show top 20 files
python main.py ~/Documents -r -chd -l 20

# Ignore node_modules and .git directories
python main.py ~/projects -r -i "*.pyc,node_modules,*.git"

# Output as JSON and pipe to jq
python main.py ~/Downloads -r -chd --json | jq '.duplicate_groups'
```

---

## How duplicate detection works

Naively hashing every file is expensive. This tool avoids it with a three-stage filter:

```
All files
   │
   ▼
[1] Group by file size
   │  Files that are alone in their size bucket cannot be duplicates.
   │  Eliminate them immediately — no I/O required.
   │
   ▼
[2] Partial hash (first 4 KB)
   │  For large files (> 4 KB), hash only the first chunk.
   │  Files that diverge here are eliminated cheaply.
   │
   ▼
[3] Full SHA-256 hash
      Only files that survived both filters are fully hashed.
      Matches here are confirmed duplicates.
```

Files under 4 KB skip straight to full hashing (partial and full hash are equivalent). Files over `MAX_FILE_SIZE` (100 MB) are skipped entirely and counted in the summary.

Hashing runs in a `ThreadPoolExecutor`. The default is 4 workers; this is I/O-bound work so thread count can be increased, but gains plateau quickly depending on your disk.

---

## Output

### Terminal (default)

```
╭─────────────────────────────────────────╮
│ Directory: /home/user/projects          │
╰─────────────────────────────────────────╯
✔ Found 1,423 files total.

Files by Extension
Extension    Count
.py            312
.js            208
.json           97
...

┏━━━━┳━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━┓
┃ #  ┃ File Name          ┃    Size ┃
┡━━━━╇━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━┩
│  1 │ bundle.js          │  4.2 MB │
│  2 │ vendor.js          │  3.1 MB │
...

Potential Duplicates Found:
Group:
 ↳ /home/user/projects/src/logo.png
 ↳ /home/user/projects/public/logo.png

╭──── Scan Summary ─────────────────────╮
│ Errors: 0   Skipped: 0   Fails: 0    │
╰───────────────────────────────────────╯
```

### JSON mode (`--json`)

```json
{
  "scan_metadata": {
    "directory": "/home/user/projects",
    "total_files": 1423,
    "scan_summary": {
      "errors": 0,
      "skipped": 0,
      "hash_failures": 0
    }
  },
  "extension_stats": { ".py": 312, ".js": 208 },
  "largest_files": [
    {
      "rank": 1,
      "path": "bundle.js",
      "size_bytes": 4404019,
      "size_human": "4.2 MB"
    }
  ],
  "duplicate_groups": [
    {
      "count": 2,
      "files": [
        "/home/user/projects/src/logo.png",
        "/home/user/projects/public/logo.png"
      ]
    }
  ]
}
```

---

## Project structure

```
direcotry_analyzer/
├── main.py          # CLI entrypoint, argument parsing, orchestration
├── scanner.py       # Recursive directory traversal
├── stats.py         # File counts, extension breakdown, largest files
├── duplicates.py    # Two-phase hashing pipeline, ThreadPoolExecutor
├── report.py        # Rich terminal output (tables, panels, columns)
├── rich_console.py  # Shared console instance, JSON mode config
└── test.py          # pytest suite
```

---

## Running tests

```bash
pip install pytest
pytest test.py -v
```

The test suite covers:

- Empty (zero-byte) files — grouped and detected as duplicates
- Same-size files with different content — confirmed not duplicates
- Unreadable files (`chmod 000`) — hasher returns `None`, failures counted
- Duplicate detection end-to-end — single group, multi-group, 4-way matches
- `MAX_FILE_SIZE` threshold skip via `monkeypatch`
- Stats module — file count, size ordering, extension grouping

> **Note:** Permission tests are automatically skipped when running as root (UID 0), since root bypasses DAC permissions. Run as a non-root user for full coverage.

---

## Logging

All runs append to `app.log` in the working directory. Use `-v` to promote debug lines to the terminal output as well.

```bash
# Tail logs while a large scan runs
tail -f app.log
```

---

## Known limitations

- Files over 100 MB are skipped during duplicate detection
- Symlinks are not followed
- Duplicate detection compares content only — metadata (name, timestamps) is ignored
- `--json` suppresses all Rich output; errors still go to `app.log`

# Directory Analyzer

A fast, terminal-friendly CLI for analyzing directories — counts files, ranks by size, detects duplicates, and summarizes extension distribution.

Built with a two-phase hashing pipeline (partial → full SHA-256) and optional multithreaded execution to avoid unnecessary I/O on large trees.

---

## Features

- Recursive directory scanning with configurable depth
- File extension breakdown with top-N filtering
- Largest files ranking
- Duplicate detection via size grouping → partial hash → full SHA-256
- JSON output mode for piping into other tools
- Rich terminal UI with progress bars and formatted tables
- Structured logging to `app.log` with optional verbose mode

---

## Installation

**Requirements:** Python 3.10+

```bash
git clone https://github.com/zobam7/direcotry_analyzer.git
cd direcotry_analyzer
pip install rich
```

No other dependencies. The standard library covers `hashlib`, `pathlib`, `argparse`, `heapq`, `logging`, and `concurrent.futures`.

---

## Usage

```bash
python main.py <directory> [options]
```

### Options

| Flag                         | Description                             | Default |
| ---------------------------- | --------------------------------------- | ------- |
| `-r`, `--recursive`          | Scan subdirectories                     | off     |
| `-m`, `--max-depth`          | Max recursion depth                     | `3`     |
| `-chd`, `--check-duplicates` | Run duplicate detection                 | off     |
| `-l`, `--limit`              | Number of largest files to show         | `5`     |
| `-t`, `--top-ext`            | Number of top extensions to show        | `10`    |
| `-i`, `--ignore`             | Comma-separated glob patterns to ignore | —       |
| `-v`, `--verbose`            | Show full file paths + debug logs       | off     |
| `--json`                     | Output results as JSON (suppresses UI)  | off     |

### Examples

```bash
# Basic scan
python main.py ~/Documents

# Recursive scan, check for duplicates, show top 20 files
python main.py ~/Documents -r -chd -l 20

# Ignore node_modules and .git directories
python main.py ~/projects -r -i "*.pyc,node_modules,*.git"

# Output as JSON and pipe to jq
python main.py ~/Downloads -r -chd --json | jq '.duplicate_groups'
```

---

## How duplicate detection works

Naively hashing every file is expensive. This tool avoids it with a three-stage filter:

```
All files
   │
   ▼
[1] Group by file size
   │  Files that are alone in their size bucket cannot be duplicates.
   │  Eliminate them immediately — no I/O required.
   │
   ▼
[2] Partial hash (first 4 KB)
   │  For large files (> 4 KB), hash only the first chunk.
   │  Files that diverge here are eliminated cheaply.
   │
   ▼
[3] Full SHA-256 hash
      Only files that survived both filters are fully hashed.
      Matches here are confirmed duplicates.
```

Files under 4 KB skip straight to full hashing (partial and full hash are equivalent). Files over `MAX_FILE_SIZE` (100 MB) are skipped entirely and counted in the summary.

Hashing runs in a `ThreadPoolExecutor`. The default is 4 workers; this is I/O-bound work so thread count can be increased, but gains plateau quickly depending on your disk.

---

## Output

### Terminal (default)

```
╭─────────────────────────────────────────╮
│ Directory: /home/user/projects          │
╰─────────────────────────────────────────╯
✔ Found 1,423 files total.

Files by Extension
Extension    Count
.py            312
.js            208
.json           97
...

┏━━━━┳━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━┓
┃ #  ┃ File Name          ┃    Size ┃
┡━━━━╇━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━┩
│  1 │ bundle.js          │  4.2 MB │
│  2 │ vendor.js          │  3.1 MB │
...

Potential Duplicates Found:
Group:
 ↳ /home/user/projects/src/logo.png
 ↳ /home/user/projects/public/logo.png

╭──── Scan Summary ─────────────────────╮
│ Errors: 0   Skipped: 0   Fails: 0    │
╰───────────────────────────────────────╯
```

### JSON mode (`--json`)

```json
{
  "scan_metadata": {
    "directory": "/home/user/projects",
    "total_files": 1423,
    "scan_summary": {
      "errors": 0,
      "skipped": 0,
      "hash_failures": 0
    }
  },
  "extension_stats": { ".py": 312, ".js": 208 },
  "largest_files": [
    {
      "rank": 1,
      "path": "bundle.js",
      "size_bytes": 4404019,
      "size_human": "4.2 MB"
    }
  ],
  "duplicate_groups": [
    {
      "count": 2,
      "files": [
        "/home/user/projects/src/logo.png",
        "/home/user/projects/public/logo.png"
      ]
    }
  ]
}
```

---

## Project structure

```
direcotry_analyzer/
├── main.py          # CLI entrypoint, argument parsing, orchestration
├── scanner.py       # Recursive directory traversal
├── stats.py         # File counts, extension breakdown, largest files
├── duplicates.py    # Two-phase hashing pipeline, ThreadPoolExecutor
├── report.py        # Rich terminal output (tables, panels, columns)
├── rich_console.py  # Shared console instance, JSON mode config
└── test.py          # pytest suite
```

---

## Running tests

```bash
pip install pytest
pytest test.py -v
```

The test suite covers:

- Empty (zero-byte) files — grouped and detected as duplicates
- Same-size files with different content — confirmed not duplicates
- Unreadable files (`chmod 000`) — hasher returns `None`, failures counted
- Duplicate detection end-to-end — single group, multi-group, 4-way matches
- `MAX_FILE_SIZE` threshold skip via `monkeypatch`
- Stats module — file count, size ordering, extension grouping

> **Note:** Permission tests are automatically skipped when running as root (UID 0), since root bypasses DAC permissions. Run as a non-root user for full coverage.

---

## Logging

All runs append to `app.log` in the working directory. Use `-v` to promote debug lines to the terminal output as well.

```bash
# Tail logs while a large scan runs
tail -f app.log
```

---

## Known limitations

- Files over 100 MB are skipped during duplicate detection
- Symlinks are not followed
- Duplicate detection compares content only — metadata (name, timestamps) is ignored
- `--json` suppresses all Rich output; errors still go to `app.log`
