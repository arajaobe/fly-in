"""Move the drones turn by turn while respecting every capacity."""

from dataclasses import dataclass

from network import Network
from route_planner import RoutingError


@dataclass
class Move:
    """One drone moving during one turn.

    Attributes:
        drone: Drone number, starting at 1.
        origin: Zone the drone leaves.
        destination: Zone the drone goes to.
        connection: Name of the connection used.
        on_connection: True if the drone ends the turn on the connection
            (first of the two turns needed to enter a restricted zone).
    """

    drone: int
    origin: str
    destination: str
    connection: str
    on_connection: bool = False

    def __str__(self) -> str:
        """Format the move for the output, e.g. 'D1-roof1'."""
        if self.on_connection:
            return f"D{self.drone}-{self.connection}"
        return f"D{self.drone}-{self.destination}"


class TurnScheduler:
    """Decide, turn by turn, which drones move and which ones wait.

    Drone number i follows route i modulo the number of routes, so the
    fleet is spread over every shortest route.

    Attributes:
        network: The map.
        routes: Route of each drone, indexed by drone number - 1.
        step: Index, in its route, of the zone each drone is in.
        heading_to: For each drone on a connection toward a restricted
            zone, the (origin, destination) of that move, else None.
        drones_in_zone: Number of drones in (or heading to) each zone.
    """

    def __init__(self, network: Network, routes: list[list[str]]) -> None:
        """Place every drone on the start zone.

        Args:
            network: The map.
            routes: The routes to share between the drones.
        """
        self.network = network
        drones = range(network.nb_drones)
        self.routes = [routes[drone % len(routes)] for drone in drones]
        self.step = [0 for _ in drones]
        self.heading_to: list[tuple[str, str] | None] = [None for _ in drones]
        self.drones_in_zone = {name: 0 for name in network.zones}
        self.drones_in_zone[network.start.name] = network.nb_drones

    def run(self) -> list[list[Move]]:
        """Play every turn until all drones are delivered.

        Returns:
            For each turn, the moves made during that turn.

        Raises:
            RoutingError: If no drone can move although some are left.
        """
        turns: list[list[Move]] = []
        while not self._all_delivered():
            moves = self._play_turn()
            if not moves:
                raise RoutingError("the drones are stuck (deadlock)")
            turns.append(moves)
        return turns

    def _all_delivered(self) -> bool:
        """Tell whether every drone has reached the end zone."""
        return all(
            self._is_delivered(drone) for drone in range(len(self.routes))
        )

    def _is_delivered(self, drone: int) -> bool:
        """Tell whether one drone has reached the end of its route."""
        return self.step[drone] == len(self.routes[drone]) - 1

    def _play_turn(self) -> list[Move]:
        """Play one turn.

        Drones already on a connection go first: they must land this
        turn. Then each other drone moves to the next zone of its route
        if that zone and the connection still have room, else it waits.

        Returns:
            The moves of this turn, sorted by drone number.
        """
        drones_on_connection: dict[str, int] = {}
        moves = self._land_drones_on_connections(drones_on_connection)
        landed = {move.drone - 1 for move in moves}

        for drone in range(len(self.routes)):
            if drone in landed or self._is_delivered(drone):
                continue
            route = self.routes[drone]
            origin = route[self.step[drone]]
            destination = route[self.step[drone] + 1]
            connection = self.network.connection_between(origin, destination)

            zone_full = (self.drones_in_zone[destination]
                         >= self.network.capacity_of(destination))
            connection_full = (drones_on_connection.get(connection.name, 0)
                               >= connection.capacity)
            if zone_full or connection_full:
                continue  # the drone waits

            self.drones_in_zone[origin] -= 1
            self.drones_in_zone[destination] += 1
            drones_on_connection[connection.name] = (
                drones_on_connection.get(connection.name, 0) + 1
            )
            enters_restricted = self.network.zones[destination].is_restricted
            if enters_restricted:
                self.heading_to[drone] = (origin, destination)
            else:
                self.step[drone] += 1
            moves.append(Move(drone + 1, origin, destination,
                              connection.name, enters_restricted))
        return sorted(moves, key=lambda move: move.drone)

    def _land_drones_on_connections(
        self, drones_on_connection: dict[str, int]
    ) -> list[Move]:
        """Finish the moves toward restricted zones started last turn.

        The destination zone was already reserved when the move started,
        so these drones always land.

        Args:
            drones_on_connection: Drones using each connection this turn,
                updated with the landing drones.

        Returns:
            The landing moves.
        """
        moves: list[Move] = []
        for drone, heading in enumerate(self.heading_to):
            if heading is None:
                continue
            origin, destination = heading
            connection = self.network.connection_between(origin, destination)
            drones_on_connection[connection.name] = (
                drones_on_connection.get(connection.name, 0) + 1
            )
            self.heading_to[drone] = None
            self.step[drone] += 1
            moves.append(
                Move(drone + 1, origin, destination, connection.name)
            )
        return moves
