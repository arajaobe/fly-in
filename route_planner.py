"""Find the shortest routes from the start zone to the end zone."""

from network import Network


class RoutingError(Exception):
    """Raised when the drones cannot be routed to the end zone."""


class RoutePlanner:
    """Find every shortest route, with routes through priority zones first.

    Attributes:
        network: The map to route the drones on.
        graph: For each zone, its neighbors and the cost to enter them.
            Blocked zones are left out, so no route can use them.
    """

    def __init__(self, network: Network) -> None:
        """Build the graph used by the search.

        Args:
            network: The map to route the drones on.
        """
        self.network = network
        self.graph = self._build_graph()

    def _build_graph(self) -> dict[str, dict[str, int]]:
        """Build the adjacency map {zone: {neighbor: cost to enter it}}.

        Connections go both ways, and blocked zones are skipped.

        Returns:
            The adjacency map, with zones in the order they first appear
            in the connections.
        """
        zones = self.network.zones
        graph: dict[str, dict[str, int]] = {}
        for link in self.network.connections:
            zone_a, zone_b = zones[link.zone_a], zones[link.zone_b]
            if zone_a.is_blocked or zone_b.is_blocked:
                continue
            graph.setdefault(zone_a.name, {})[zone_b.name] = zone_b.cost
            graph.setdefault(zone_b.name, {})[zone_a.name] = zone_a.cost
        return graph

    def plan(self) -> list[list[str]]:
        """Find the routes the drones will follow.

        Returns:
            Every shortest route (a list of zone names from start to end),
            routes through priority zones first.

        Raises:
            RoutingError: If the end zone cannot be reached.
        """
        routes = self._all_shortest_routes()
        return sorted(routes, key=self._priority_zone_count, reverse=True)

    def _shortest_predecessors(self) -> dict[str, list[str]]:
        """Run Dijkstra from the start, keeping every best predecessor.

        A zone usually keeps one predecessor. When two neighbors reach it
        with the same best cost, both are kept, so that every shortest
        route can be rebuilt afterwards.

        Returns:
            For each zone, the zones just before it on a shortest route.
        """
        start = self.network.start.name
        distance = {zone: float("inf") for zone in self.graph}
        predecessors: dict[str, list[str]] = {zone: [] for zone in self.graph}
        if start not in self.graph:
            return predecessors
        distance[start] = 0

        unvisited = list(self.graph)
        while unvisited:
            current = min(unvisited, key=lambda zone: distance[zone])
            if distance[current] == float("inf"):
                break
            unvisited.remove(current)
            for neighbor, cost in self.graph[current].items():
                new_distance = distance[current] + cost
                if new_distance < distance[neighbor]:
                    distance[neighbor] = new_distance
                    predecessors[neighbor] = [current]
                elif new_distance == distance[neighbor]:
                    predecessors[neighbor].append(current)
        return predecessors

    def _all_shortest_routes(self) -> list[list[str]]:
        """Rebuild every shortest route by walking back from the end zone.

        Returns:
            Every shortest route, as lists of zone names.

        Raises:
            RoutingError: If the end zone cannot be reached.
        """
        predecessors = self._shortest_predecessors()
        start, end = self.network.start.name, self.network.end.name
        if not predecessors.get(end):
            raise RoutingError(
                f"no route from '{start}' to '{end}' "
                "(blocked zones cannot be crossed)"
            )

        routes: list[list[str]] = []
        unfinished: list[list[str]] = [[end]]
        while unfinished:
            route = unfinished.pop()
            if route[0] == start:
                routes.append(route)
                continue
            for previous in predecessors[route[0]]:
                unfinished.append([previous] + route)
        return routes

    def _priority_zone_count(self, route: list[str]) -> int:
        """Count the priority zones on a route.

        Args:
            route: List of zone names.

        Returns:
            How many zones of the route are priority zones.
        """
        zones = self.network.zones
        return sum(1 for name in route if zones[name].is_priority)
