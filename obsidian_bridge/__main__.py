"""
CLI entry point for Obsidian Bridge.

Usage:
    python -m obsidian_bridge <command> [arguments]

Commands:
    setup [path]       Configure vault path (auto-detects if no path given)
    status             Show vault stats and connection status
    summary            Print a full vault summary
    list               List all notes
    read <note>        Print the contents of a note
    search <query>     Full-text search across all notes
    tags               List all tags with counts
    tag <tag>          List notes with a specific tag
    tasks              List all open tasks
    links <note>       Show outgoing links from a note
    backlinks <note>   Show notes that link to a given note
"""

import sys
import json

from .config import setup_vault, load_config, validate_vault_path
from .vault import Vault


def cmd_setup(args):
    path = args[0] if args else None
    config, msg = setup_vault(path)
    print(msg)
    return 0 if config else 1


def cmd_status(args):
    cfg = load_config()
    vault_path = cfg.get("vault_path", "")
    if not vault_path:
        print("No vault configured. Run: python -m obsidian_bridge setup /path/to/vault")
        return 1
    valid, msg = validate_vault_path(vault_path)
    print(f"Vault path: {vault_path}")
    print(f"Status: {msg}")
    if valid:
        v = Vault(vault_path)
        v.index()
        stats = v.vault_stats()
        print(f"Notes: {stats['total_notes']}")
        print(f"Tags: {stats['total_tags']}")
        print(f"Open tasks: {stats['open_tasks']}")
    return 0 if valid else 1


def cmd_summary(args):
    v = _get_vault()
    v.index()
    print(v.vault_summary())


def cmd_list(args):
    v = _get_vault()
    v.index()
    notes = v.list_notes()
    if not notes:
        print("No notes found in vault.")
        return
    for path in notes:
        note = v.notes[path]
        tags = " ".join(f"#{t}" for t in note.tags)
        suffix = f"  [{tags}]" if tags else ""
        print(f"  {path}{suffix}")
    print(f"\n{len(notes)} notes total")


def cmd_read(args):
    if not args:
        print("Usage: python -m obsidian_bridge read <note-title-or-path>")
        return 1
    v = _get_vault()
    v.index()
    query = " ".join(args)
    content = v.read_note(query)
    if content is None:
        print(f"Note not found: {query}")
        return 1
    print(content)


def cmd_search(args):
    if not args:
        print("Usage: python -m obsidian_bridge search <query>")
        return 1
    v = _get_vault()
    v.index()
    query = " ".join(args)
    results = v.search(query)
    if not results:
        print(f"No results for: {query}")
        return
    for path, lines in results:
        print(f"\n--- {path} ({len(lines)} matches) ---")
        for line_num, line_text in lines[:5]:
            print(f"  L{line_num}: {line_text}")
        if len(lines) > 5:
            print(f"  ... and {len(lines) - 5} more matches")
    print(f"\n{len(results)} notes matched")


def cmd_tags(args):
    v = _get_vault()
    v.index()
    tags = v.get_all_tags()
    if not tags:
        print("No tags found.")
        return
    for tag, count in tags.items():
        print(f"  #{tag} ({count})")
    print(f"\n{len(tags)} tags total")


def cmd_tag(args):
    if not args:
        print("Usage: python -m obsidian_bridge tag <tag-name>")
        return 1
    v = _get_vault()
    v.index()
    tag = args[0].lstrip("#")
    paths = v.search_by_tag(tag)
    if not paths:
        print(f"No notes with tag: #{tag}")
        return
    for path in paths:
        print(f"  {path}")
    print(f"\n{len(paths)} notes with #{tag}")


def cmd_tasks(args):
    include_done = "--all" in args
    v = _get_vault()
    v.index()
    tasks = v.get_all_tasks(include_done=include_done)
    if not tasks:
        print("No open tasks found." if not include_done else "No tasks found.")
        return
    current_source = None
    for task in sorted(tasks, key=lambda t: t["source_note"]):
        if task["source_note"] != current_source:
            current_source = task["source_note"]
            print(f"\n{current_source}:")
        marker = "x" if task["done"] else " "
        print(f"  [{marker}] {task['text']}")
    print(f"\n{len(tasks)} tasks")


def cmd_links(args):
    if not args:
        print("Usage: python -m obsidian_bridge links <note>")
        return 1
    v = _get_vault()
    v.index()
    query = " ".join(args)
    links = v.get_links_from(query)
    if not links:
        print(f"No outgoing links from: {query}")
        return
    print(f"Outgoing links from '{query}':")
    for link in links:
        print(f"  -> [[{link}]]")


def cmd_backlinks(args):
    if not args:
        print("Usage: python -m obsidian_bridge backlinks <note>")
        return 1
    v = _get_vault()
    v.index()
    query = " ".join(args)
    backlinks = v.get_backlinks(query)
    if not backlinks:
        print(f"No backlinks to: {query}")
        return
    print(f"Notes linking to '{query}':")
    for bl in backlinks:
        print(f"  <- {bl}")


def cmd_export_json(args):
    """Export the entire vault index as JSON for programmatic use."""
    v = _get_vault()
    v.index()
    data = {
        "vault": str(v.root),
        "stats": v.vault_stats(),
        "notes": {},
    }
    for path, note in v.notes.items():
        data["notes"][path] = {
            "title": note.title,
            "tags": note.tags,
            "links": note.links,
            "aliases": note.aliases,
            "headings": note.headings,
            "tasks": note.tasks,
            "frontmatter": note.frontmatter,
            "summary": note.summary(300),
        }
    print(json.dumps(data, indent=2, default=str))


def _get_vault():
    cfg = load_config()
    vault_path = cfg.get("vault_path", "")
    if not vault_path:
        print("No vault configured. Run: python -m obsidian_bridge setup /path/to/vault")
        sys.exit(1)
    return Vault(vault_path)


COMMANDS = {
    "setup": cmd_setup,
    "status": cmd_status,
    "summary": cmd_summary,
    "list": cmd_list,
    "read": cmd_read,
    "search": cmd_search,
    "tags": cmd_tags,
    "tag": cmd_tag,
    "tasks": cmd_tasks,
    "links": cmd_links,
    "backlinks": cmd_backlinks,
    "export": cmd_export_json,
}


def main():
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help", "help"):
        print(__doc__.strip())
        print("\nAvailable commands:")
        for name in COMMANDS:
            print(f"  {name}")
        return 0

    command = sys.argv[1]
    if command not in COMMANDS:
        print(f"Unknown command: {command}")
        print(f"Run 'python -m obsidian_bridge help' for usage.")
        return 1

    return COMMANDS[command](sys.argv[2:])


if __name__ == "__main__":
    sys.exit(main() or 0)
