from pathlib import Path

from connection import Connection
from exceptions import ParseError
from graph import Graph
from zone import Zone

ZONE_TYPES = {"normal", "priority", "restricted", "blocked"}


def parse_metadata(metadata: str, line_no: int = 1) -> dict[str, str]:
    """Parse a bracketed metadata section without interpreting its values."""
    metadata = metadata.strip()
    if not metadata.startswith("[") or not metadata.endswith("]"):
        raise ParseError(f"Line {line_no}: malformed metadata")

    values: dict[str, str] = {}
    tokens = metadata[1:-1].split()
    for token in tokens:
        parts = token.split("=", 1)
        if len(parts) != 2 or not all(parts):
            raise ParseError(f"Line {line_no}: malformed metadata token {token}")
        key, value = parts
        if key in values:
            raise ParseError(f"Line {line_no}: duplicate metadata key {key}")
        values[key] = value
    return values


def _separate_metadata(text: str, line_no: int) -> tuple[str, dict[str, str]]:
    text = text.strip()
    opening = text.rfind(" [")
    if opening < 0:
        if text.endswith(" ]"):
            raise ParseError(f"Line {line_no}: malformed metadata")
        return text, {}
    body = text[:opening].strip()
    return body, parse_metadata(text[opening + 1 :], line_no)


def _parse_integer(value: str, field: str, line_no: int) -> int:
    try:
        return int(value)
    except ValueError as error:
        raise ParseError(f"Line {line_no}: {field} must be an integer") from error


def _validate_metadata_keys(
    metadata: dict[str, str], allowed: set[str], line_no: int
) -> None:
    for key in metadata:
        if key not in allowed:
            raise ParseError(f"Line {line_no}: unknown metadata key {key}")


def _add_zone(
    graph: Graph,
    name: str,
    x: int,
    y: int,
    metadata: dict[str, str],
    line_no: int,
) -> None:
    if not name or "-" in name:
        raise ParseError(f"Line {line_no}: zone names must not contain dashes or spaces")
    if name in graph.zones:
        raise ParseError(f"Line {line_no}: duplicate zone {name}")

    _validate_metadata_keys(metadata, {"zone", "color", "max_drones"}, line_no)
    zone_type = metadata.get("zone", "normal")
    if zone_type not in ZONE_TYPES:
        raise ParseError(f"Line {line_no}: invalid zone type {zone_type}")

    max_drones = _parse_integer(metadata.get("max_drones", "1"), "max_drones", line_no)
    if max_drones <= 0:
        raise ParseError(f"Line {line_no}: max_drones must be greater than 0")

    graph.zones[name] = Zone(
        name=name,
        x=x,
        y=y,
        zone_type=zone_type,
        zone_color=metadata.get("color", "none"),
        max_drones=max_drones,
    )


def _route_line(
    graph: Graph,
    line: str,
    line_no: int,
    seen_connections: set[frozenset[str]],
) -> None:
    line_type, separator, content = line.partition(":")
    if not separator:
        raise ParseError(f"Line {line_no}: expected a line type followed by ':'")

    line_type = line_type.strip()
    content = content.strip()

    if line_type == "nb_drones":
        if graph.drones:
            raise ParseError(f"Line {line_no}: duplicate nb_drones")
        graph.drones = _parse_integer(content, "nb_drones", line_no)
        if graph.drones <= 0:
            raise ParseError(f"Line {line_no}: nb_drones must be greater than 0")
        return

    if line_type in {"start_hub", "hub", "end_hub"}:
        body, metadata = _separate_metadata(content, line_no)
        fields = body.split()
        if len(fields) != 3:
            raise ParseError(
                f"Line {line_no}: {line_type} requires a name and x/y coordinates"
            )
        name = fields[0]
        x = _parse_integer(fields[1], "x coordinate", line_no)
        y = _parse_integer(fields[2], "y coordinate", line_no)
        if line_type == "start_hub" and graph.start:
            raise ParseError(f"Line {line_no}: duplicate start hub")
        if line_type == "end_hub" and graph.end:
            raise ParseError(f"Line {line_no}: duplicate end hub")
        _add_zone(graph, name, x, y, metadata, line_no)
        if line_type == "start_hub":
            graph.start = name
        elif line_type == "end_hub":
            graph.end = name
        return

    if line_type == "connection":
        body, metadata = _separate_metadata(content, line_no)
        _validate_metadata_keys(metadata, {"max_link_capacity"}, line_no)
        endpoints = body.split("-")
        if len(endpoints) != 2 or not all(endpoint.strip() for endpoint in endpoints):
            raise ParseError(f"Line {line_no}: connection must be in source-destination form")
        source, destination = (endpoint.strip() for endpoint in endpoints)
        if source not in graph.zones:
            raise ParseError(f"Line {line_no}: unknown connection source {source}")
        if destination not in graph.zones:
            raise ParseError(f"Line {line_no}: unknown connection destination {destination}")
        if source == destination:
            raise ParseError(f"Line {line_no}: connection cannot link a zone to itself")
        connection_pair = frozenset((source, destination))
        if connection_pair in seen_connections:
            raise ParseError(f"Line {line_no}: duplicate connection {source}-{destination}")
        capacity = _parse_integer(
            metadata.get("max_link_capacity", "1"), "max_link_capacity", line_no
        )
        if capacity <= 0:
            raise ParseError(f"Line {line_no}: max_link_capacity must be greater than 0")
        graph.connections.append(
            Connection(
                source=source,
                destination=destination,
                max_link_capacity=capacity,
            )
        )
        seen_connections.add(connection_pair)
        return

    raise ParseError(f"Line {line_no}: unknown line type {line_type}")


def parse_map(map_path: str | Path) -> Graph:
    graph = Graph()
    seen_connections: set[frozenset[str]] = set()
    with Path(map_path).open(encoding="utf-8") as map_file:
        for line_no, raw_line in enumerate(map_file, start=1):
            line = raw_line.split("#", 1)[0].strip()
            if not line:
                continue
            _route_line(graph, line, line_no, seen_connections)

    if not graph.start:
        raise ParseError("Missing start_hub")
    if not graph.end:
        raise ParseError("Missing end_hub")
    if graph.drones <= 0:
        raise ParseError("nb_drones must be greater than 0")
    return graph
