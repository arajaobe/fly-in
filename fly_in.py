"""Entry point: read a map, route the drones, print and animate the turns.

Usage: python3 fly_in.py <map_file>
"""

import sys

from map_parser import MapError, MapParser
from route_planner import RoutePlanner, RoutingError
from scheduler import Move, TurnScheduler


class FlyIn:
    """Run the whole simulation for one map file."""

    def run(self, arguments: list[str]) -> int:
        """Run the simulation and report any error.

        Args:
            arguments: Command-line arguments (sys.argv).

        Returns:
            The exit status: 0 on success, 1 on error.
        """
        if len(arguments) != 2:
            print("Usage: python3 fly_in.py <map_file>")
            return 1
        try:
            self.simulate(arguments[1])
        except KeyboardInterrupt:
            print("\nThe program was stopped by the user.")
        except ModuleNotFoundError as error:
            print(f"ERROR: the module '{error.name}' is not installed, "
                  "run 'make install' first")
            return 1
        except (MapError, RoutingError) as error:
            print(f"ERROR: {error}")
            return 1
        except Exception as error:
            print(f"ERROR: {type(error).__name__}: {error}")
            return 1
        return 0

    def simulate(self, map_path: str) -> None:
        """Parse the map, plan the routes, print the turns, then animate.

        The turns are printed before the window opens, so the output is
        shown even if no display is available. The animation module is
        imported only here, so a missing pygame does not hide the output.

        Args:
            map_path: Path of the map file.
        """
        network = MapParser(map_path).parse()
        routes = RoutePlanner(network).plan()
        turns = TurnScheduler(network, routes).run()
        self.print_turns(turns)
        from animation import DroneAnimation
        DroneAnimation(network, turns).run()

    def print_turns(self, turns: list[list[Move]]) -> None:
        """Print one line per turn, listing the moves of that turn.

        Args:
            turns: The moves of each turn.
        """
        for moves in turns:
            print(" ".join(str(move) for move in moves))


if __name__ == "__main__":
    sys.exit(FlyIn().run(sys.argv))
