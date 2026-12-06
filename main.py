import argparse
from pathlib import Path

from graph import Graph
from parser import parse_map

ROOT_DIR = Path(__file__).resolve().parent
LINEAR_PATH = ROOT_DIR / "maps" / "medium" / "01_dead_end_trap.txt"


def format_graph(graph: Graph) -> str:
    lines = [
        f"Drones: {graph.drones}",
        "",
        f"Start: {graph.start}",
        "",
        f"End: {graph.end}",
        "",
        "Zones:",
    ]
    lines.extend(f"- {name}" for name in graph.zones)
    lines.extend(["", "metadata:"])
    lines.extend(
        f"- {name}: {zone.zone_type}, {zone.zone_color}, max_drones={zone.max_drones}"
        for name, zone in graph.zones.items()
    )
    lines.extend(["", "Connections:"])
    lines.extend(
        f"- {connection.source}-{connection.destination}, max_link_capacity={connection.max_link_capacity}"
        for connection in graph.connections
    )
    return "\n".join(lines)


def main() -> None:
    argument_parser = argparse.ArgumentParser(description="Parse and display a drone map.")
    argument_parser.add_argument("map_path", nargs="?", type=Path, default=LINEAR_PATH)
    arguments = argument_parser.parse_args()
    print(format_graph(parse_map(arguments.map_path)))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"Error: {e}")