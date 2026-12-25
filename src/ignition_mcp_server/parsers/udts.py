"""UDT parser — extract User Defined Type definitions from tag exports."""

from __future__ import annotations

from typing import Any

from ignition_mcp_server.parsers.tags import load_tag_tree
from ignition_mcp_server.project_source import ProjectSource


def list_udts(source: ProjectSource, tags_file: str = "") -> list[str]:
    """Return names of all UDT definitions, with their folder path if they are nested."""
    return sorted(name for name, _ in _find_udts(load_tag_tree(source, tags_file=tags_file)))


def get_udt(
    source: ProjectSource, udt_name: str | None = None, tags_file: str = ""
) -> list[dict[str, Any]]:
    """Return UDT definition(s). If udt_name is None, return all."""
    found = _find_udts(load_tag_tree(source, tags_file=tags_file))
    if udt_name:
        found = [(n, t) for n, t in found if udt_name in (n, t["name"])]
    return [{**_summarize_udt(t), "name": n} for n, t in found]


def _find_udts(tags: list[dict[str, Any]], folder: str = "") -> list[tuple[str, dict[str, Any]]]:
    """Find UDT definitions at any depth. Ignition keeps them under a "_types_" folder."""
    found: list[tuple[str, dict[str, Any]]] = []
    for tag in tags:
        path = f"{folder}/{tag['name']}" if folder else tag["name"]
        if tag.get("tagType") == "UdtType":
            found.append((path.removeprefix("_types_/"), tag))
        elif tag.get("tagType") == "Folder":
            found.extend(_find_udts(tag.get("tags", []), path))
    return found


def _summarize_udt(udt: dict[str, Any]) -> dict[str, Any]:
    """Produce a compact summary of a UDT definition."""
    members = []
    for tag in udt.get("tags", []):
        member: dict[str, Any] = {"name": tag["name"], "tagType": tag.get("tagType", "AtomicTag")}
        for key in ("dataType", "value", "documentation", "valueSource"):
            if key in tag:
                member[key] = tag[key]
        members.append(member)

    result: dict[str, Any] = {"name": udt["name"], "members": members}
    if "parameters" in udt:
        result["parameters"] = udt["parameters"]
    if "documentation" in udt:
        result["documentation"] = udt["documentation"]
    return result
