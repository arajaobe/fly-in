"""Data model of a drone network: zones, connections and the whole map."""

from dataclasses import dataclass

ZONE_TYPES = ("normal", "blocked", "restricted", "priority")


@dataclass
class Zone:
    """A zone (hub) where drones can stop.

    Attributes:
        name: Unique name of the zone.
        x: X coordinate on the map.
        y: Y coordinate on the map.
        zone_type: One of "normal", "blocked", "restricted", "priority".
        color: Color name used by the animation.
        max_drones: How many drones the zone can hold at the same time.
    """

    name: str
    x: int
    y: int
    zone_type: str = "normal"
    color: str = "gray"
    max_drones: int = 1

    @property
    def is_blocked(self) -> bool:
        """Whether drones are forbidden to enter this zone."""
        return self.zone_type == "blocked"

    @property
    def is_restricted(self) -> bool:
        """Whether entering this zone takes two turns."""
        return self.zone_type == "restricted"

    @property
    def is_priority(self) -> bool:
        """Whether routes through this zone should be preferred."""
        return self.zone_type == "priority"

    @property
    def cost(self) -> int:
        """Number of turns needed to enter this zone."""
        return 2 if self.is_restricted else 1


@dataclass
class Connection:
    """A two-way link between two zones.

    Attributes:
        zone_a: Name of the first zone, as written in the map file.
        zone_b: Name of the second zone, as written in the map file.
        capacity: How many drones can use the link during the same turn.
    """

    zone_a: str
    zone_b: str
    capacity: int = 1

    @property
    def name(self) -> str:
        """Name of the connection, as written in the map file."""
        return f"{self.zone_a}-{self.zone_b}"


@dataclass
class Network:
    """The whole map: drones, zones and connections.

    Attributes:
        nb_drones: Number of drones to deliver.
        start: Zone where every drone starts.
        end: Zone every drone must reach.
        zones: Every zone (start and end included), by name, in file order.
        connections: Every connection, in file order.
    """

    nb_drones: int
    start: Zone
    end: Zone
    zones: dict[str, Zone]
    connections: list[Connection]

    def __post_init__(self) -> None:
        """Index the connections by their pair of zones, in any order."""
        self._connection_index: dict[frozenset[str], Connection] = {
            frozenset((link.zone_a, link.zone_b)): link
            for link in self.connections
        }

    def capacity_of(self, zone_name: str) -> int:
        """Get how many drones a zone can hold at the same time.

        The start and end zones have no limit, so they can hold the
        whole fleet.

        Args:
            zone_name: Name of the zone.

        Returns:
            The maximum number of drones in the zone.
        """
        if zone_name in (self.start.name, self.end.name):
            return self.nb_drones
        return self.zones[zone_name].max_drones

    def connection_between(self, first: str, second: str) -> Connection:
        """Find the connection that joins two zones.

        Args:
            first: Name of one zone.
            second: Name of the other zone.

        Returns:
            The connection joining the two zones.

        Raises:
            KeyError: If the two zones are not connected.
        """
        return self._connection_index[frozenset((first, second))]
