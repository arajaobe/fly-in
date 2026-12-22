*This project has been created as part of the 42 curriculum by arajaobe*

# Fly-in

## Description

**Fly-in** is a drone-routing simulator. A fleet of drones starts in one hub and must reach a destination hub across a network of zones (hubs) joined by connections, in as few simulation turns as possible, while respecting capacity constraints.

The program:

1. **Parses** a map file describing the network (number of drones, start/end_hub, intermediate hubs, connections, and their metadata).
2. **Builds a graph** of the network, with weights that depend on each zone type.
3. **Computes the shortest paths** from start to end and **schedules every drone turn by turn**, so that no hub or connection ever exceeds its capacity.
4. **Prints** the moves of each turn in the terminal, and **animates** them in a Pygame window.

### Rules of the simulation

| Element | Meaning |
|---|---|
| `zone=normal` | Standard zone, entering it takes 1 turn. |
| `zone=priority` | Takes 1 turn, and is preferred when several shortest paths exist. |
| `zone=restricted` | Takes **2 turns** to enter (the drone is on the link during the first turn). |
| `zone=blocked` | Inaccessible, never used. |
| `max_drones=N` | Max number of drones in a hub at the same time (default `1`; the start and end hubs accept the whole fleet). |
| `max_link_capacity=N` | Max number of drones using one connection in the same turn (default `1`). |
| `color=...` | Color of the hub in the visualisation: any single word (unknown names are drawn gray). |

### Project structure

```
.
├── fly_in.py         # Entry point (FlyIn): parse → plan → schedule → print → animate
├── map_parser.py     # MapParser: reads and validates the map file (MapError)
├── network.py        # Data model: Zone, Connection, Network
├── route_planner.py  # RoutePlanner: Dijkstra + every shortest route (RoutingError)
├── scheduler.py      # TurnScheduler: moves the drones turn by turn (Move)
├── animation.py      # DroneAnimation: Pygame window
├── drone_sprite.png  # Drone image used by the animation
├── maps/             # Map files provided with the subject
├── Makefile
├── setup.cfg         # flake8 / mypy settings (skip the virtual environment)
└── requirements.txt  # pygame==2.6.1 / flake8==7.4.1 / mypy==2.4.1
```

## Instructions

### Requirements

- Python **3.10+**
- `pygame 2.6.1` (installed automatically by the Makefile)
- `flake8 7.4.1`, `flake8-docstrings 1.7.0` (checks the PEP 257 docstrings) and `mypy 2.4.1` (installed automatically by the Makefile)
- A graphical environment (the visualisation opens a 1900×800 window)

### Installation

```bash
make install
```

This creates a virtual environment and installs `requirements.txt` in it.

### Execution

```bash
make run MAP=maps/easy/01_linear_path.txt
```

or, without the Makefile:

```bash
pip install -r requirements.txt
python3 fly_in.py maps/easy/01_linear_path.txt
```

If `MAP` is not given, `make run` uses `maps/easy/01_linear_path.txt`.
Without the Makefile, the map file argument is mandatory (`python3 fly_in.py` alone prints the usage).
If pygame is not installed (for example when `python3` is not the venv's), the moves are still printed, then `ERROR: the module 'pygame' is not installed, run 'make install' first` (exit status 1).

### Other Makefile rules

| Rule | Action |
|---|---|
| `make install` | Create the virtual environment and install dependencies. |
| `make run MAP=<file>` | Run the simulation on a map. |
| `make debug` | Run the program under `pdb`. |
| `make lint` | Run `flake8 .` and `mypy .` with the flags of the subject. |
| `make lint-strict` | Run `flake8 .` and `mypy . --strict`. |
| `make clean` | Remove the virtual environment and caches. |

### Map file format

```
nb_drones: 4                     # must be the first line

start_hub: start 0 0 [color=green]
hub: junction 1 0 [color=yellow max_drones=2]
hub: path_a 2 1 [zone=restricted color=blue]
end_hub: goal 3 0 [color=red]

connection: start-junction [max_link_capacity=2]
connection: junction-path_a
connection: path_a-goal
```

- `#` starts a comment (full line or end of line); blank lines are ignored.
- Hub names cannot contain `-` and must be unique. Coordinates are integers; two hubs may share the same coordinates.
- `nb_drones`, `max_drones` and `max_link_capacity` must be positive integers (`max_drones` is ignored on the start and end hubs).
- A connection can only use hubs that were defined **above** it, and cannot be duplicated (`a-b` and `b-a` are the same connection).
- Invalid files are rejected with an explicit message including the line number.

### Controls (visualisation)

| Key | Action |
|---|---|
| `Space` | Pause / resume the animation |
| `+` / `-` | Faster / slower (x0.25 to x8) |
| `r` | Restart from the first turn |
| `n` | Show / hide every zone name (only start and end are named by default) |
| Mouse over a zone | Show its name, type and drones (n / max) |
| `q` or window close | Quit |


## Example

**Input**: `maps/easy/02_simple_fork.txt`

```
nb_drones: 4

start_hub: start 0 0 [color=green]
hub: junction 1 0 [color=yellow max_drones=2]
hub: path_a 2 1 [color=blue]
hub: path_b 2 -1 [color=blue]
end_hub: goal 3 0 [color=red]

connection: start-junction [max_link_capacity=2]
connection: junction-path_a
connection: junction-path_b
connection: path_a-goal
connection: path_b-goal
```

**Output** (one line per turn, `D<n>-<hub>` means drone *n* moves to that hub):

```
D1-junction D2-junction
D1-path_b D2-path_a D3-junction D4-junction
D1-goal D2-goal D3-path_b D4-path_a
D3-goal D4-goal
```

The four drones arrive in **4 turns**. `junction` accepts only 2 drones at a time, so D3 and D4 follow one turn behind, and the two parallel branches (`path_a`, `path_b`) are both used.

**Input with a priority zone**: `maps/medium/03_priority_puzzle.txt` (5 drones). All drones take the `priority` branch (`fast_junction` → `fast_path`) instead of the `restricted` one, and the output is:

```
D1-fast_junction
D1-fast_path D2-fast_junction
D1-merge_point D2-fast_path D3-fast_junction
D1-goal D2-merge_point D3-fast_path D4-fast_junction
D2-goal D3-merge_point D4-fast_path D5-fast_junction
D3-goal D4-merge_point D5-fast_path
D4-goal D5-merge_point
D5-goal
```

**Results on the provided maps** (number of turns produced by the program):

| Map | Drones | Turns |
|---|---|---|
| easy/01_linear_path | 2 | 4 |
| easy/02_simple_fork | 4 | 4 |
| easy/03_basic_capacity | 4 | 4 |
| medium/01_dead_end_trap | 5 | 8 |
| medium/02_circular_loop | 6 | 15 |
| medium/03_priority_puzzle | 5 | 8 |
| hard/01_maze_nightmare | 8 | 13 |
| hard/02_capacity_hell | 12 | 16 |
| hard/03_ultimate_challenge | 15 | 26 |
| challenger/01_the_impossible_dream | 25 | 43 |

 ⚠️ **Note** : Simulating over 500 drones causes a display delay of more than 3 seconds after execution.

**Invalid input** is rejected with a message, for example a missing `start_hub` / `end_hub` or an unknown zone referenced in a connection.

## Algorithm choices and implementation strategy

The program runs four steps, each in its own class (see `FlyIn.simulate()` in `fly_in.py`).

### 1. Parsing (`MapParser` in `map_parser.py`)

The file is read **once, line by line, in order**. Comments and blank lines are skipped, then each `key: value` line is sent to a small method (`_parse_nb_drones`, `_parse_zone`, `_parse_connection`). Every rule of the subject is checked as soon as the line is read, so each error points to its line, e.g. `ERROR: line 4: invalid zone type 'weird'`:

- `nb_drones` must come first and be a positive integer;
- exactly one `start_hub` and one `end_hub`;
- unique zone names without `-`, integer coordinates;
- one `[key=value ...]` metadata block, with known keys only, valid zone types and positive capacities;
- connections only between zones defined above them, never duplicated (`a-b` = `b-a`).

The result is a `Network` (`network.py`): a list of `Zone` and `Connection` objects, with defaults (`zone=normal`, `max_drones=1`, `max_link_capacity=1`).

### 2. Route planning (`RoutePlanner` in `route_planner.py`)

- The network becomes a graph `{zone: {neighbor: cost}}`. Connections go **both ways**; entering a `restricted` zone costs 2, any other zone costs 1; `blocked` zones are left out, so no route can cross them.
- **Dijkstra** runs from the start zone. Instead of keeping one predecessor per zone, it keeps **every predecessor that gives the same best cost** (`_shortest_predecessors`).
- Every shortest route is then rebuilt by walking back from the end zone (`_all_shortest_routes`). If the end zone cannot be reached, a `RoutingError` is raised.
- `plan()` sorts the routes so that those with the most **priority** zones come first.

Using *all* equally short routes (not only one) is the key point: it lets the scheduler spread the fleet over several routes when one route is full.

### 3. Scheduling (`TurnScheduler` in `scheduler.py`)

The simulation is **turn-based**. Drone *i* follows route *i mod number_of_routes*. At each turn (`_play_turn`):

1. Drones that are on a connection toward a restricted zone **land first**: they must arrive this turn, and their zone was already reserved.
2. Every other drone, in order, moves to the next zone of its route only if **the zone has a free place** (`max_drones`) **and the connection is not full this turn** (`max_link_capacity`). Otherwise it **waits**. A drone leaving a zone frees its place for the drones handled after it.
3. Moving into a restricted zone takes two turns: the drone spends the first one on the connection (printed `D<n>-<connection>`).

The loop stops when every drone is in the end zone. Each move is a `Move` object; printing it gives `D<n>-<zone>` or `D<n>-<connection>`.

## Visual representation

The Pygame window (`DroneAnimation` in `animation.py`) makes the schedule easy to read:

- **Dark theme with a faint grid** (one line per map unit), so the colored zones and the drones stand out.
- **Automatic scaling and centring**: the map is scaled and centred to fit the window, whatever the coordinates are.
- **Zones** keep the `color` of the map file, drawn with a softer shade of the same color (`ZONE_PALETTE`; other valid color names are used as they are, unknown ones are gray). Their **type** is shown by a ring: gold for `priority`, coral for `restricted`; `blocked` zones are dark with a cross.
- **Names** are hidden to keep big maps readable: only the start and end zones are named. Move the mouse over a zone to see its name, type and drones in a small box, or press `n` to show every name.
- **Zone state**: each zone shows `drones inside / max_drones` (just the number of drones for the start and end zones), updated at the end of every turn.
- **Connections**: a wider line means a higher `max_link_capacity`; the connections used during the current turn are **highlighted in blue**.
- **Drones** are drawn with a transparent sprite (`drone_sprite.png`) with a dark outline, so they stand out on any zone, and **move smoothly** between zones. A drone that waits stays in its zone; a drone heading to a restricted zone stops halfway along the connection for one turn.
- **Information panel** (left): status (Running / Paused / Finished), current turn and delivered drones with progress bars, speed, controls and a legend.
- **Controls**: `Space` pause / resume, `+` / `-` speed (x0.25 to x8), `R` restart, `Q` or closing the window quits. After the last turn the window stays open on the final state.

Together with the terminal output, this makes it easy to check visually that capacities are respected and to understand why a given route was chosen.

## Resources

### References

- Python documentation: https://docs.python.org/3/
- Dijkstra's algorithm: https://en.wikipedia.org/wiki/Dijkstra%27s_algorithm
- Pygame documentation: https://www.pygame.org/docs/
- PEP 8 (style) and PEP 257 (docstrings): https://peps.python.org/pep-0008/ · https://peps.python.org/pep-0257/
- Static checks: flake8 https://flake8.pycqa.org/ · mypy https://mypy.readthedocs.io/

### Use of AI

AI (Claude) was used as a tool for gathering ideas:

- **README.md**: the structure of this file was generated with AI from the project source code.
- **Understanding concepts**: Dijkstra with multiple predecessors, Pygame interpolation, docstrings.
- **Code review and refactoring**: AI checked the project against the subject, found bugs (one-way connections, capacity errors, output format) and helped refactor the code into clearer classes and names.