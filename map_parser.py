"""Read a map file and turn it into a Network, with clear error messages."""

from network import ZONE_TYPES, Connection, Network, Zone

ZONE_KEYS = ("start_hub", "end_hub", "hub")
ZONE_METADATA = ("zone", "color", "max_drones")
CONNECTION_METADATA = ("max_link_capacity",)
DEFAULT_COLORS = {"start_hub": "blue", "end_hub": "red", "hub": "gray"}


class MapError(Exception):
    """Raised when a map file cannot be read or is invalid."""

    def __init__(self, message: str, line_number: int | None = None) -> None:
        """Build the error message, prefixed by the line number if known.

        Args:
            message: What is wrong.
            line_number: Line of the map file where the problem is.
        """
        if line_number is not None:
            message = f"line {line_number}: {message}"
        super().__init__(message)


class MapParser:
    """Read one map file, line by line, and check every rule.

    Attributes:
        path: Path of the map file.
        nb_drones: Number of drones, once the first line is read.
        start: Start zone, once found.
        end: End zone, once found.
        zones: Zones read so far, by name.
        connections: Connections read so far.
    """

    def __init__(self, path: str) -> None:
        """Prepare an empty parser for one map file.

        Args:
            path: Path of the map file.
        """
        self.path = path
        self.nb_drones: int | None = None
        self.start: Zone | None = None
        self.end: Zone | None = None
        self.zones: dict[str, Zone] = {}
        self.connections: list[Connection] = []
        self._used_coordinates: set[tuple[int, int]] = set()
        self._used_pairs: set[frozenset[str]] = set()

    def parse(self) -> Network:
        """Read the whole file and build the network.

        Returns:
            The network described by the file.

        Raises:
            MapError: If the file cannot be read or breaks a rule.
        """
        for line_number, raw_line in enumerate(self._read_lines(), 1):
            line = raw_line.split("#", 1)[0].strip()
            if line:
                self._parse_line(line, line_number)

        if self.nb_drones is None:
            raise MapError("missing 'nb_drones: <positive_integer>' line")
        if self.start is None:
            raise MapError("missing 'start_hub' zone")
        if self.end is None:
            raise MapError("missing 'end_hub' zone")
        return Network(
            self.nb_drones, self.start, self.end, self.zones, self.connections
        )

    def _read_lines(self) -> list[str]:
        """Read the lines of the map file.

        Returns:
            The lines of the file, without line endings.

        Raises:
            MapError: If the file cannot be opened or is not text.
        """
        try:
            with open(self.path, "r") as file:
                return file.read().splitlines()
        except OSError as error:
            raise MapError(
                f"cannot open map file '{self.path}': {error.strerror}"
            )
        except UnicodeDecodeError:
            raise MapError(f"map file '{self.path}' is not a text file")

    def _parse_line(self, line: str, line_number: int) -> None:
        """Dispatch one 'key: value' line to the right method.

        Args:
            line: The line, without comment and surrounding spaces.
            line_number: Line number in the file.

        Raises:
            MapError: If the line is malformed or out of place.
        """
        key, separator, value = line.partition(":")
        key, value = key.strip(), value.strip()
        if not separator:
            raise MapError(f"expected 'key: value', got '{line}'", line_number)
        if self.nb_drones is None and key != "nb_drones":
            raise MapError(
                "the first line must be 'nb_drones: <positive_integer>'",
                line_number,
            )
        if not value:
            raise MapError(f"missing value after '{key}:'", line_number)

        if key == "nb_drones":
            self._parse_nb_drones(value, line_number)
        elif key in ZONE_KEYS:
            self._parse_zone(key, value, line_number)
        elif key == "connection":
            self._parse_connection(value, line_number)
        else:
            raise MapError(f"unknown key '{key}'", line_number)

    def _parse_nb_drones(self, value: str, line_number: int) -> None:
        """Read the 'nb_drones' line.

        Args:
            value: Text after 'nb_drones:'.
            line_number: Line number in the file.

        Raises:
            MapError: If the line is repeated or the number is invalid.
        """
        if self.nb_drones is not None:
            raise MapError("'nb_drones' is defined twice", line_number)
        self.nb_drones = self._positive_integer(
            value, "nb_drones", line_number
        )

    def _parse_zone(self, key: str, value: str, line_number: int) -> None:
        """Read a 'start_hub', 'end_hub' or 'hub' line.

        Args:
            key: Which kind of zone the line defines.
            value: Text after the key, e.g. 'roof1 3 4 [zone=restricted]'.
            line_number: Line number in the file.

        Raises:
            MapError: If the zone definition is invalid.
        """
        parts = value.split(maxsplit=3)
        if len(parts) < 3:
            raise MapError(
                f"expected '{key}: <name> <x> <y> [metadata]'", line_number
            )
        name, x_text, y_text = parts[:3]
        metadata = self._parse_metadata(
            parts[3] if len(parts) == 4 else "", ZONE_METADATA, line_number
        )

        if "-" in name:
            raise MapError(
                f"zone name '{name}' must not contain '-'", line_number
            )
        if name in self.zones:
            raise MapError(f"zone '{name}' is defined twice", line_number)
        x = self._integer(x_text, "x", line_number)
        y = self._integer(y_text, "y", line_number)
        if (x, y) in self._used_coordinates:
            raise MapError(
                f"another zone already uses coordinates ({x}, {y})",
                line_number,
            )

        zone_type = metadata.get("zone", "normal")
        if zone_type not in ZONE_TYPES:
            raise MapError(
                f"invalid zone type '{zone_type}' "
                f"(expected one of: {', '.join(ZONE_TYPES)})",
                line_number,
            )
        color = metadata.get("color", DEFAULT_COLORS[key])
        if not color.isalnum():
            raise MapError(f"invalid color '{color}'", line_number)
        max_drones = 1
        if key == "hub":
            # max_drones is ignored on the start and end zones
            max_drones = self._positive_integer(
                metadata.get("max_drones", "1"), "max_drones", line_number
            )

        zone = Zone(name, x, y, zone_type, color, max_drones)
        if key == "start_hub":
            if self.start is not None:
                raise MapError("'start_hub' is defined twice", line_number)
            self.start = zone
        elif key == "end_hub":
            if self.end is not None:
                raise MapError("'end_hub' is defined twice", line_number)
            self.end = zone
        self.zones[name] = zone
        self._used_coordinates.add((x, y))

    def _parse_connection(self, value: str, line_number: int) -> None:
        """Read a 'connection' line.

        Args:
            value: Text after 'connection:', e.g. 'a-b [max_link_capacity=2]'.
            line_number: Line number in the file.

        Raises:
            MapError: If the connection is invalid.
        """
        parts = value.split(maxsplit=1)
        metadata = self._parse_metadata(
            parts[1] if len(parts) == 2 else "",
            CONNECTION_METADATA,
            line_number,
        )
        names = parts[0].split("-")
        if len(names) != 2 or not all(names):
            raise MapError(
                "expected 'connection: <zone1>-<zone2> [metadata]'",
                line_number,
            )
        zone_a, zone_b = names
        for name in names:
            if name not in self.zones:
                raise MapError(
                    f"unknown zone '{name}' (zones must be defined "
                    "before their connections)",
                    line_number,
                )
        if zone_a == zone_b:
            raise MapError(
                f"zone '{zone_a}' cannot be connected to itself", line_number
            )
        pair = frozenset(names)
        if pair in self._used_pairs:
            raise MapError(
                f"connection '{zone_a}-{zone_b}' is defined twice",
                line_number,
            )
        capacity = self._positive_integer(
            metadata.get("max_link_capacity", "1"),
            "max_link_capacity",
            line_number,
        )
        self.connections.append(Connection(zone_a, zone_b, capacity))
        self._used_pairs.add(pair)

    def _parse_metadata(
        self, text: str, allowed_keys: tuple[str, ...], line_number: int
    ) -> dict[str, str]:
        """Read an optional '[key=value key=value]' block.

        Args:
            text: The block, or an empty string if there is none.
            allowed_keys: Keys accepted in this block.
            line_number: Line number in the file.

        Returns:
            The metadata as a {key: value} dictionary.

        Raises:
            MapError: If the block is malformed or has an unknown key.
        """
        if not text:
            return {}
        if (not text.startswith("[") or not text.endswith("]")
                or text.count("[") != 1 or text.count("]") != 1):
            raise MapError(
                f"metadata must be one '[key=value ...]' block, got '{text}'",
                line_number,
            )
        items = text[1:-1].split()
        if not items:
            raise MapError("empty metadata block '[]'", line_number)

        metadata: dict[str, str] = {}
        for item in items:
            key, separator, value = item.partition("=")
            if not separator or not key or not value or "=" in value:
                raise MapError(
                    f"invalid metadata '{item}' (expected key=value)",
                    line_number,
                )
            if key not in allowed_keys:
                raise MapError(
                    f"unknown metadata '{key}' "
                    f"(allowed: {', '.join(allowed_keys)})",
                    line_number,
                )
            if key in metadata:
                raise MapError(
                    f"metadata '{key}' is given twice", line_number
                )
            metadata[key] = value
        return metadata

    def _integer(self, text: str, field: str, line_number: int) -> int:
        """Convert a coordinate to an integer.

        Args:
            text: The text to convert.
            field: Name of the field, used in the error message.
            line_number: Line number in the file.

        Returns:
            The integer value.

        Raises:
            MapError: If the text is not an integer.
        """
        try:
            return int(text)
        except ValueError:
            raise MapError(
                f"'{field}' must be an integer, got '{text}'", line_number
            )

    def _positive_integer(
        self, text: str, field: str, line_number: int
    ) -> int:
        """Convert a count or capacity to a positive integer.

        Args:
            text: The text to convert.
            field: Name of the field, used in the error message.
            line_number: Line number in the file.

        Returns:
            The positive integer value.

        Raises:
            MapError: If the text is not a positive integer.
        """
        if not text.isdigit() or int(text) <= 0:
            raise MapError(
                f"'{field}' must be a positive integer, got '{text}'",
                line_number,
            )
        return int(text)
