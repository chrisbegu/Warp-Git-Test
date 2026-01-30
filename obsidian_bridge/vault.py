"""
Vault — the main interface for reading and querying an Obsidian vault.

Usage:
    from obsidian_bridge.vault import Vault
    v = Vault("/path/to/vault")
    v.index()
    results = v.search("machine learning")
"""

import os
from collections import defaultdict
from pathlib import Path

from .config import load_config, validate_vault_path
from .parser import ObsidianNote, parse_note


class Vault:
    """High-level API for interacting with an Obsidian vault."""

    def __init__(self, vault_path=None):
        """
        Parameters
        ----------
        vault_path : str or Path, optional
            Explicit vault path. If omitted, reads from saved config.
        """
        if vault_path is None:
            cfg = load_config()
            vault_path = cfg.get("vault_path", "")

        if not vault_path:
            raise ValueError(
                "No vault path provided and none found in config. "
                "Run: python -m obsidian_bridge setup /path/to/vault"
            )

        self.root = Path(vault_path).resolve()
        valid, msg = validate_vault_path(self.root)
        if not valid:
            raise ValueError(msg)

        self._config = load_config()
        self._excluded = set(self._config.get("excluded_folders", []))
        self._extensions = set(self._config.get("supported_extensions", [".md"]))

        # Indexed data (populated by .index())
        self.notes: dict[str, ObsidianNote] = {}  # relative_path -> note
        self._tag_index: dict[str, list[str]] = defaultdict(list)
        self._link_graph: dict[str, list[str]] = defaultdict(list)  # outgoing links
        self._backlinks: dict[str, list[str]] = defaultdict(list)

    # ------------------------------------------------------------------
    # Indexing
    # ------------------------------------------------------------------

    def index(self):
        """Walk the vault and parse every markdown note."""
        self.notes.clear()
        self._tag_index.clear()
        self._link_graph.clear()
        self._backlinks.clear()

        for dirpath, dirnames, filenames in os.walk(self.root):
            # Prune excluded folders in-place
            dirnames[:] = [
                d for d in dirnames if d not in self._excluded
            ]
            for fname in filenames:
                fpath = Path(dirpath) / fname
                if fpath.suffix.lower() not in self._extensions:
                    continue
                note = parse_note(fpath, vault_root=self.root)
                self.notes[note.path] = note

                for tag in note.tags:
                    self._tag_index[tag].append(note.path)

                for link_target in note.links:
                    self._link_graph[note.path].append(link_target)

        # Build backlinks
        for source, targets in self._link_graph.items():
            for target in targets:
                resolved = self._resolve_link(target)
                if resolved:
                    self._backlinks[resolved].append(source)

        return self

    def _resolve_link(self, link_text):
        """Resolve a wiki-link target to a note's relative path."""
        # Exact match by title (stem)
        for path, note in self.notes.items():
            if note.title == link_text:
                return path
            if link_text in note.aliases:
                return path
        # Partial path match
        for path in self.notes:
            if path.endswith(link_text + ".md") or path.endswith(link_text):
                return path
        return None

    # ------------------------------------------------------------------
    # Reading
    # ------------------------------------------------------------------

    def get_note(self, title_or_path):
        """Retrieve a single note by title or relative path."""
        # Direct path match
        if title_or_path in self.notes:
            return self.notes[title_or_path]
        # Title match
        for path, note in self.notes.items():
            if note.title.lower() == title_or_path.lower():
                return note
            if title_or_path.lower() in [a.lower() for a in note.aliases]:
                return note
        return None

    def read_note(self, title_or_path):
        """Return the full text content of a note."""
        note = self.get_note(title_or_path)
        if note:
            return note.content
        return None

    def list_notes(self):
        """Return a sorted list of all note relative paths."""
        return sorted(self.notes.keys())

    def list_folders(self):
        """Return a sorted list of all unique folders in the vault."""
        folders = set()
        for path in self.notes:
            parent = str(Path(path).parent)
            if parent != ".":
                folders.add(parent)
        return sorted(folders)

    # ------------------------------------------------------------------
    # Search
    # ------------------------------------------------------------------

    def search(self, query, case_sensitive=False):
        """
        Full-text search across all notes.

        Returns list of (note_path, [matching_lines]) sorted by relevance.
        """
        results = []
        q = query if case_sensitive else query.lower()

        for path, note in self.notes.items():
            content = note.content if case_sensitive else note.content.lower()
            title = note.title if case_sensitive else note.title.lower()

            if q in content or q in title:
                # Collect matching lines for context
                matching_lines = []
                for i, line in enumerate(note.content.split("\n"), 1):
                    compare_line = line if case_sensitive else line.lower()
                    if q in compare_line:
                        matching_lines.append((i, line.strip()))
                results.append((path, matching_lines))

        # Sort by number of matches (most relevant first)
        results.sort(key=lambda r: len(r[1]), reverse=True)
        return results

    def search_by_tag(self, tag):
        """Return all note paths that have a given tag."""
        tag = tag.lstrip("#")
        return self._tag_index.get(tag, [])

    def search_by_link(self, target_title):
        """Return all notes that link TO the given note title."""
        resolved = self._resolve_link(target_title)
        if resolved:
            return self._backlinks.get(resolved, [])
        return []

    # ------------------------------------------------------------------
    # Tasks
    # ------------------------------------------------------------------

    def get_all_tasks(self, include_done=False):
        """
        Extract tasks from every note.

        Returns list of dicts: {text, done, source_note, raw}
        """
        all_tasks = []
        for path, note in self.notes.items():
            for task in note.tasks:
                if not include_done and task["done"]:
                    continue
                all_tasks.append({
                    "text": task["text"],
                    "done": task["done"],
                    "source_note": path,
                    "raw": task["raw"],
                })
        return all_tasks

    def get_tasks_from_note(self, title_or_path, include_done=False):
        """Extract tasks from a specific note."""
        note = self.get_note(title_or_path)
        if not note:
            return []
        tasks = []
        for task in note.tasks:
            if not include_done and task["done"]:
                continue
            tasks.append({
                "text": task["text"],
                "done": task["done"],
                "source_note": note.path,
                "raw": task["raw"],
            })
        return tasks

    # ------------------------------------------------------------------
    # Knowledge graph / analysis
    # ------------------------------------------------------------------

    def get_links_from(self, title_or_path):
        """Get outgoing links from a note."""
        note = self.get_note(title_or_path)
        if not note:
            return []
        return note.links

    def get_backlinks(self, title_or_path):
        """Get notes that link to the given note."""
        note = self.get_note(title_or_path)
        if not note:
            return []
        return self._backlinks.get(note.path, [])

    def get_all_tags(self):
        """Return a dict of tag -> count."""
        tag_counts = {}
        for tag, paths in self._tag_index.items():
            tag_counts[tag] = len(paths)
        return dict(sorted(tag_counts.items(), key=lambda x: -x[1]))

    def vault_stats(self):
        """Return summary statistics about the vault."""
        total_tasks = sum(len(n.tasks) for n in self.notes.values())
        open_tasks = sum(
            sum(1 for t in n.tasks if not t["done"])
            for n in self.notes.values()
        )
        return {
            "total_notes": len(self.notes),
            "total_folders": len(self.list_folders()),
            "total_tags": len(self._tag_index),
            "total_links": sum(len(v) for v in self._link_graph.values()),
            "total_tasks": total_tasks,
            "open_tasks": open_tasks,
            "completed_tasks": total_tasks - open_tasks,
        }

    def vault_summary(self):
        """Generate a human-readable vault summary."""
        stats = self.vault_stats()
        tags = self.get_all_tags()
        top_tags = list(tags.items())[:15]

        lines = [
            f"Obsidian Vault: {self.root.name}",
            f"Location: {self.root}",
            f"",
            f"Notes: {stats['total_notes']}",
            f"Folders: {stats['total_folders']}",
            f"Tags: {stats['total_tags']}",
            f"Internal links: {stats['total_links']}",
            f"Tasks: {stats['open_tasks']} open / {stats['total_tasks']} total",
            f"",
        ]

        if top_tags:
            lines.append("Top tags:")
            for tag, count in top_tags:
                lines.append(f"  #{tag} ({count})")

        folders = self.list_folders()
        if folders:
            lines.append("")
            lines.append("Folders:")
            for folder in folders:
                note_count = sum(
                    1 for p in self.notes if p.startswith(folder + os.sep) or p.startswith(folder + "/")
                )
                lines.append(f"  {folder}/ ({note_count} notes)")

        return "\n".join(lines)
