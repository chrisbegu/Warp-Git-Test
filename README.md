# Obsidian Bridge

Connect AI assistants to your Obsidian vault. Read, search, and extract information from your notes so AI can use your vault as persistent memory.

## Features

- **Vault auto-detection** — scans common locations to find your Obsidian vault
- **Full-text search** — search across all notes by keyword
- **Tag-based search** — find notes by tag
- **Task extraction** — pull open/completed tasks from all notes
- **Knowledge graph** — traverse wiki-links and backlinks between notes
- **Vault summary** — stats, top tags, folder structure at a glance
- **JSON export** — dump the full vault index for programmatic use
- **Zero dependencies** — pure Python, no external packages required

## Quick Start

```bash
# 1. Point to your vault (auto-detects if omitted)
python -m obsidian_bridge setup /path/to/your/vault

# 2. Check connection
python -m obsidian_bridge status

# 3. Explore
python -m obsidian_bridge summary
python -m obsidian_bridge list
python -m obsidian_bridge search "project ideas"
python -m obsidian_bridge tasks
```

## Commands

| Command | Description |
|---|---|
| `setup [path]` | Configure vault path (auto-detects if no path given) |
| `status` | Show vault connection status and basic stats |
| `summary` | Print full vault summary with tags and folders |
| `list` | List all notes with their tags |
| `read <note>` | Print the full contents of a note |
| `search <query>` | Full-text search across all notes |
| `tags` | List all tags with usage counts |
| `tag <name>` | List notes with a specific tag |
| `tasks` | List all open tasks (use `--all` to include completed) |
| `links <note>` | Show outgoing wiki-links from a note |
| `backlinks <note>` | Show notes that link to a given note |
| `export` | Export full vault index as JSON |

## Python API

```python
from obsidian_bridge.vault import Vault

v = Vault("/path/to/your/vault")
v.index()

# Search
results = v.search("meeting notes")

# Read a specific note
content = v.read_note("Daily Log")

# Get all open tasks
tasks = v.get_all_tasks()

# Vault overview
print(v.vault_summary())

# Tag exploration
tags = v.get_all_tags()
notes = v.search_by_tag("project")

# Knowledge graph
links = v.get_links_from("Index")
backlinks = v.get_backlinks("Index")
```

## How It Works

Obsidian Bridge reads your vault's markdown files directly from disk. It parses:

- **YAML frontmatter** — metadata like tags, aliases, dates
- **Inline tags** — `#tag` references anywhere in note body
- **Wiki-links** — `[[Note Name]]` and `[[Note Name|Display Text]]`
- **Tasks** — `- [ ] open` and `- [x] completed` checkboxes
- **Headings** — document structure (h1 through h6)

No Obsidian plugins or API keys are needed. The vault is read-only — nothing is modified.

## Configuration

Config is stored in `vault_config.json` at the project root:

```json
{
  "vault_path": "/home/user/Documents/MyVault",
  "excluded_folders": [".obsidian", ".trash", ".git"],
  "index_attachments": false,
  "supported_extensions": [".md"]
}
```

## Project Structure

```
obsidian_bridge/
├── __init__.py     # Package metadata
├── __main__.py     # CLI entry point
├── config.py       # Vault detection and configuration
├── parser.py       # Markdown/Obsidian note parser
└── vault.py        # Main Vault API (read, search, tasks, graph)
```
