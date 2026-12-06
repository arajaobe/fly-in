
from dataclasses import dataclass, field

from zone import Zone
from connection import Connection

@dataclass
class Graph:
    drones: int = 0

    zones: dict[str, Zone] = field(default_factory=dict)
    connections: list[Connection] = field(default_factory=list)

    start: str = ""
    end: str = ""

