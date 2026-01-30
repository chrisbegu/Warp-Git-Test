"""
Markdown and Obsidian-flavored note parser.

Extracts frontmatter (YAML), tags, wiki-links, tasks, headings, and body text
from Obsidian markdown files.
"""

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


@dataclass
class ObsidianNote:
    """Parsed representation of a single Obsidian note."""

    path: str
    title: str
    content: str
    frontmatter: dict = field(default_factory=dict)
    tags: list = field(default_factory=list)
    links: list = field(default_factory=list)
    tasks: list = field(default_factory=list)
    headings: list = field(default_factory=list)
    aliases: list = field(default_factory=list)

    @property
    def relative_path(self):
        return self.path

    def summary(self, max_length=200):
        """Return first max_length characters of body content (no frontmatter)."""
        body = self.body_text()
        if len(body) <= max_length:
            return body
        return body[:max_length].rsplit(" ", 1)[0] + "…"

    def body_text(self):
        """Return content without YAML frontmatter block."""
        text = self.content
        if text.startswith("---"):
            end = text.find("---", 3)
            if end != -1:
                text = text[end + 3:].lstrip("\n")
        return text


# ---------------------------------------------------------------------------
# Parsing helpers
# ---------------------------------------------------------------------------

_FRONTMATTER_RE = re.compile(r"^---\n(.*?)\n---", re.DOTALL)
_TAG_INLINE_RE = re.compile(r"(?:^|\s)#([A-Za-z0-9_/\-]+)")
_WIKILINK_RE = re.compile(r"\[\[([^\]|]+)(?:\|[^\]]+)?\]\]")
_TASK_RE = re.compile(r"^(\s*)-\s+\[([ xX\-])\]\s+(.+)$", re.MULTILINE)
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+)$", re.MULTILINE)


def _parse_simple_yaml(text):
    """
    Minimal YAML-like parser for frontmatter.
    Handles key: value, key: [list], and multi-line lists (- item).
    Does NOT require PyYAML.
    """
    result = {}
    current_key = None
    current_list = None

    for line in text.split("\n"):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue

        # List continuation
        if stripped.startswith("- ") and current_key and current_list is not None:
            current_list.append(stripped[2:].strip().strip('"').strip("'"))
            result[current_key] = current_list
            continue

        # Key: value
        if ":" in stripped:
            key, _, value = stripped.partition(":")
            key = key.strip()
            value = value.strip()

            if current_key and current_list is not None:
                result[current_key] = current_list

            current_key = key
            current_list = None

            if value.startswith("[") and value.endswith("]"):
                # Inline list: [a, b, c]
                items = value[1:-1].split(",")
                result[key] = [i.strip().strip('"').strip("'") for i in items if i.strip()]
            elif value == "":
                # Could be start of a multi-line list
                current_list = []
            elif value.lower() in ("true", "false"):
                result[key] = value.lower() == "true"
            else:
                try:
                    result[key] = int(value)
                except ValueError:
                    try:
                        result[key] = float(value)
                    except ValueError:
                        result[key] = value.strip('"').strip("'")

    if current_key and current_list is not None and current_key not in result:
        result[current_key] = current_list

    return result


def parse_note(file_path, vault_root=None):
    """
    Parse a markdown file into an ObsidianNote.

    Parameters
    ----------
    file_path : str or Path
        Absolute or relative path to the .md file.
    vault_root : str or Path, optional
        Root of the Obsidian vault, used to compute relative path.
    """
    file_path = Path(file_path)
    with open(file_path, "r", encoding="utf-8", errors="replace") as f:
        content = f.read()

    title = file_path.stem

    # Frontmatter
    frontmatter = {}
    fm_match = _FRONTMATTER_RE.match(content)
    if fm_match:
        frontmatter = _parse_simple_yaml(fm_match.group(1))

    # Tags from frontmatter + inline
    tags = []
    if "tags" in frontmatter:
        fm_tags = frontmatter["tags"]
        if isinstance(fm_tags, list):
            tags.extend(fm_tags)
        elif isinstance(fm_tags, str):
            tags.extend([t.strip() for t in fm_tags.replace(",", " ").split()])
    tags.extend(_TAG_INLINE_RE.findall(content))
    tags = sorted(set(tags))

    # Aliases
    aliases = []
    if "aliases" in frontmatter:
        a = frontmatter["aliases"]
        if isinstance(a, list):
            aliases = a
        elif isinstance(a, str):
            aliases = [a]

    # Wiki-links
    links = _WIKILINK_RE.findall(content)
    links = sorted(set(links))

    # Tasks
    tasks = []
    for match in _TASK_RE.finditer(content):
        indent, status_char, text = match.groups()
        done = status_char.lower() == "x"
        tasks.append({"text": text.strip(), "done": done, "raw": match.group(0).strip()})

    # Headings
    headings = []
    for match in _HEADING_RE.finditer(content):
        level = len(match.group(1))
        headings.append({"level": level, "text": match.group(2).strip()})

    # Relative path
    rel = str(file_path)
    if vault_root:
        try:
            rel = str(file_path.relative_to(vault_root))
        except ValueError:
            pass

    return ObsidianNote(
        path=rel,
        title=title,
        content=content,
        frontmatter=frontmatter,
        tags=tags,
        links=links,
        tasks=tasks,
        headings=headings,
        aliases=aliases,
    )
