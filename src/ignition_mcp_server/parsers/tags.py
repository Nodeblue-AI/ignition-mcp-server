"""Tag parser — read Ignition tag JSON exports.

Tags belong to the gateway, not to a project, so a normal project export has none. They are
exported separately from the Tag Browser as JSON. Tags are looked up in this order:

1. an explicit tag export file
2. a tags/<provider>/tags.json inside the project
3. a tag export saved next to the project (default provider only)
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ignition_mcp_server.project_source import ProjectSource

NO_TAGS_MESSAGE = (
    "No tags found. Ignition project exports do not include tags. In the Designer's Tag Browser, "
    "open More Options, choose Export Tags, and pass the JSON file as tags_file (or save it next "
    "to the project as tags.json)."
)


def load_tag_export(path: str | Path) -> list[dict[str, Any]]:
    """Read a Tag Browser JSON export and return its top-level tags."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ValueError(f"Tag export is not valid JSON (XML exports are not supported): {path}") from e
    # A provider or multi-tag export wraps its tags; exporting one folder or tag gives just that.
    if isinstance(data, dict) and data.get("name") and data.get("tagType", "Provider") != "Provider":
        data = [data]
    elif isinstance(data, dict):
        data = data.get("tags")
    if not isinstance(data, list) or not all(isinstance(t, dict) and "name" in t for t in data):
        raise ValueError(f"Not an Ignition tag export: {path}")
    return data


def find_tag_export(source: ProjectSource) -> Path | None:
    """Find a tag export saved next to the project, by exact file name only."""
    if source.path is None:
        return None
    stem = source.path.stem if source.path.is_file() else source.path.name
    for name in (f"{stem}-tags.json", f"{stem}_tags.json", "tags.json"):
        candidate = source.path.parent / name
        if candidate.is_file():
            return candidate
    return None


def load_tag_tree(
    source: ProjectSource, provider: str = "default", tags_file: str = ""
) -> list[dict[str, Any]]:
    """Return the raw tag tree for a provider, or an empty list if there isn't one."""
    if tags_file:
        return load_tag_export(tags_file)
    try:
        data = source.read_json(f"tags/{provider}/tags.json")
    except (FileNotFoundError, KeyError):
        export = find_tag_export(source) if provider == "default" else None
        return load_tag_export(export) if export else []
    tags = data.get("tags", data) if isinstance(data, dict) else data
    return tags if isinstance(tags, list) else []


def has_tags(source: ProjectSource, tags_file: str = "") -> bool:
    """True if there is any place to read tags from."""
    return bool(tags_file or list_tag_providers(source))


def parse_tags(
    source: ProjectSource, tag_path: str = "", provider: str = "default", tags_file: str = ""
) -> list[dict[str, Any]]:
    """Parse tags from the project, optionally filtered by path.

    Args:
        source: Project source to read from.
        tag_path: Optional folder path to filter (e.g. "Pumps/P101").
        provider: Tag provider name (default: "default"). Use list_tag_providers() to discover.
        tags_file: Optional Tag Browser JSON export. Overrides provider.
    """
    tags = load_tag_tree(source, provider, tags_file)

    if not tag_path:
        return _summarize_tags(tags)

    # Walk path segments to find the target folder
    parts = [p for p in tag_path.strip("/").split("/") if p]
    current = tags
    for part in parts:
        found = None
        for tag in current:
            if tag.get("name") == part and tag.get("tagType") == "Folder":
                found = tag.get("tags", [])
                break
        if found is None:
            return []
        current = found

    return _summarize_tags(current)


def list_tag_providers(source: ProjectSource) -> list[str]:
    """Return all tag provider names found in the project."""
    providers: list[str] = []
    # Directory source: look for tags/*/tags.json
    # Zip source: look for <prefix>tags/*/tags.json
    # Use list_resources pattern — check for known structure
    try:
        # Try reading the tags directory listing via resource enumeration
        # Both source types support read_resource, so probe common providers
        for candidate in _discover_providers(source):
            providers.append(candidate)
    except Exception:
        pass
    if not providers:
        # Fallback: check if default exists
        try:
            source.read_json("tags/default/tags.json")
            providers.append("default")
        except (FileNotFoundError, KeyError):
            if find_tag_export(source):
                providers.append("default")
    return sorted(providers)


def _discover_providers(source: ProjectSource) -> list[str]:
    """Discover tag providers by inspecting the project structure."""
    from ignition_mcp_server.project_source import DirectoryProjectSource, ZipProjectSource

    providers: list[str] = []
    if isinstance(source, DirectoryProjectSource):
        tags_dir = source._root / "tags"
        if tags_dir.is_dir():
            for child in tags_dir.iterdir():
                if child.is_dir() and (child / "tags.json").exists():
                    providers.append(child.name)
    elif isinstance(source, ZipProjectSource):
        import re
        pattern = re.compile(re.escape(source._prefix) + r"tags/([^/]+)/tags\.json$")
        for name in source._zf.namelist():
            m = pattern.match(name)
            if m:
                providers.append(m.group(1))
    return providers


def _summarize_tags(tags: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return a compact summary of each tag."""
    results = []
    for tag in tags:
        entry: dict[str, Any] = {"name": tag["name"], "tagType": tag.get("tagType", "AtomicTag")}
        if entry["tagType"] == "Folder":
            entry["childCount"] = len(tag.get("tags", []))
        else:
            for key in ("dataType", "valueSource", "opcItemPath", "opcServer", "value", "documentation", "typeId"):
                if key in tag:
                    entry[key] = tag[key]
        results.append(entry)
    return results
