"""Pygame window that animates the drones moving on the network."""

import math
import os

import pygame
import pygame.gfxdraw

from network import Network, Zone
from scheduler import Move

WINDOW_WIDTH = 1900
WINDOW_HEIGHT = 800
PANEL_WIDTH = 270
MARGIN = 70
MAX_PIXELS_PER_UNIT = 80
ZONE_RADIUS = 24
RING_GAP = 5
DRONE_SIZE = 30
FRAMES_PER_SECOND = 60
TURN_PROGRESS_PER_FRAME = 0.01
SPEEDS = (0.25, 0.5, 1.0, 2.0, 4.0, 8.0)
SHOW_NEW_COUNTS_FROM = 0.85
SPRITE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "drone_sprite.png")

Color = tuple[int, int, int]
Point = tuple[float, float]

# Window theme
BACKGROUND: Color = (24, 26, 38)
GRID: Color = (31, 34, 49)
PANEL_BACKGROUND: Color = (32, 35, 51)
PANEL_BORDER: Color = (52, 57, 80)
TEXT: Color = (232, 234, 242)
MUTED_TEXT: Color = (148, 154, 178)
CONNECTION: Color = (70, 77, 104)
ACTIVE_CONNECTION: Color = (110, 196, 255)
ZONE_OUTLINE: Color = (14, 15, 24)
RUNNING: Color = (92, 212, 135)
PAUSED: Color = (255, 112, 96)
FINISHED: Color = (110, 196, 255)

# Zone types
TYPE_RINGS: dict[str, Color] = {
    "priority": (250, 204, 84),
    "restricted": (255, 112, 96),
}
BLOCKED_FILL: Color = (62, 64, 80)
BLOCKED_CROSS: Color = (150, 152, 170)

# Softer shades for the color names of the map files. The zone keeps
# the color given by the map, drawn with a shade that suits the theme.
ZONE_PALETTE: dict[str, Color] = {
    "red": (235, 87, 87),
    "darkred": (176, 52, 64),
    "crimson": (222, 64, 92),
    "maroon": (148, 52, 74),
    "orange": (245, 152, 66),
    "gold": (236, 190, 64),
    "yellow": (246, 214, 92),
    "brown": (168, 116, 78),
    "green": (82, 196, 120),
    "lime": (166, 226, 92),
    "cyan": (72, 204, 222),
    "blue": (84, 140, 240),
    "purple": (156, 108, 234),
    "violet": (190, 136, 244),
    "magenta": (222, 96, 204),
    "pink": (242, 136, 190),
    "white": (236, 238, 244),
    "gray": (150, 155, 172),
    "grey": (150, 155, 172),
    "black": (52, 54, 66),
}
UNKNOWN_COLOR: Color = (150, 155, 172)


class DroneAnimation:
    """Draw the network and move each drone smoothly, turn after turn.

    Keys: Space pauses or resumes, + and - change the speed, R restarts,
    N shows or hides the zone names, Q (or closing the window) quits.
    Moving the mouse over a zone shows its name, type and drones.
    After the last turn the window stays open on the final state.

    Attributes:
        network: The map to draw.
        turns: The moves of each turn.
        turn: Index of the turn being played.
        progress: How far the current turn has gone, between 0 and 1.
        paused: Whether the animation is paused.
        show_names: Whether every zone name is written on the map. Only
            the start and end names are written when it is False.
        speed_index: Index of the current speed in SPEEDS.
        scale: Pixels per map unit.
        offset_x: Horizontal shift, in pixels, to center the map.
        offset_y: Vertical shift, in pixels, to center the map.
        drone_positions: For each drone, its map position at the start
            of each turn and after the last one.
        zone_counts: Number of drones in each zone at the start of each
            turn and after the last one.
        used_connections: Names of the connections used in each turn.
    """

    def __init__(self, network: Network, turns: list[list[Move]]) -> None:
        """Open the window and prepare everything that will be drawn.

        Args:
            network: The map to draw.
            turns: The moves of each turn.
        """
        pygame.init()
        pygame.display.set_caption("Fly-in")
        self.screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
        self.clock = pygame.time.Clock()
        self.drone_image = pygame.transform.smoothscale(
            pygame.image.load(SPRITE_PATH).convert_alpha(),
            (DRONE_SIZE, DRONE_SIZE),
        )
        self.small_font = pygame.font.SysFont("dejavusans,arial", 12)
        self.count_font = pygame.font.SysFont("dejavusans,arial", 14)
        self.panel_font = pygame.font.SysFont("dejavusans,arial", 17)
        self.title_font = pygame.font.SysFont("dejavusans,arial", 28,
                                              bold=True)

        self.network = network
        self.turns = turns
        self.turn = 0
        self.progress = 0.0
        self.paused = False
        self.show_names = False
        self.speed_index = SPEEDS.index(1.0)
        self.scale, self.offset_x, self.offset_y = self._fit_to_window()
        self.drone_positions = self._compute_drone_positions()
        self.zone_counts = self._compute_zone_counts()
        self.used_connections = [{move.connection for move in moves}
                                 for moves in turns]

    # ----- preparation -------------------------------------------------

    def _fit_to_window(self) -> tuple[float, float, float]:
        """Compute the scale and offsets that center the map.

        The map is drawn to the right of the information panel.

        Returns:
            Tuple (pixels per map unit, x offset, y offset).
        """
        xs = [zone.x for zone in self.network.zones.values()]
        ys = [zone.y for zone in self.network.zones.values()]
        width = max(max(xs) - min(xs), 1)
        height = max(max(ys) - min(ys), 1)
        area_width = WINDOW_WIDTH - PANEL_WIDTH
        scale = min(MAX_PIXELS_PER_UNIT,
                    (area_width - 2 * MARGIN) / width,
                    (WINDOW_HEIGHT - 2 * MARGIN) / height)
        offset_x = (PANEL_WIDTH + (area_width - width * scale) / 2
                    - min(xs) * scale)
        offset_y = (WINDOW_HEIGHT - height * scale) / 2 - min(ys) * scale
        return scale, offset_x, offset_y

    def _compute_drone_positions(self) -> list[list[Point]]:
        """Compute where each drone is at the end of every turn.

        A drone that waits keeps its position. A drone on a connection
        toward a restricted zone is drawn halfway along the connection.

        Returns:
            For each drone, its position before the first turn, then
            after each turn.
        """
        start = self._zone_position(self.network.start.name)
        positions = [[start] for _ in range(self.network.nb_drones)]
        for moves in self.turns:
            for drone_positions in positions:
                drone_positions.append(drone_positions[-1])
            for move in moves:
                destination = self._zone_position(move.destination)
                if move.on_connection:
                    origin = self._zone_position(move.origin)
                    destination = self._between(origin, destination, 0.5)
                positions[move.drone - 1][-1] = destination
        return positions

    def _compute_zone_counts(self) -> list[dict[str, int]]:
        """Count the drones in each zone at the end of every turn.

        Drones on a connection are not counted in any zone.

        Returns:
            For each turn, a {zone name: number of drones} dictionary,
            starting with the situation before the first turn.
        """
        start = self.network.start.name
        location: list[str | None] = [start] * self.network.nb_drones
        counts = [self._count(location)]
        for moves in self.turns:
            for move in moves:
                location[move.drone - 1] = (
                    None if move.on_connection else move.destination
                )
            counts.append(self._count(location))
        return counts

    def _count(self, location: list[str | None]) -> dict[str, int]:
        """Count how many drones are in each zone.

        Args:
            location: Zone of each drone, or None if on a connection.

        Returns:
            Number of drones in each zone.
        """
        counts = {name: 0 for name in self.network.zones}
        for zone_name in location:
            if zone_name is not None:
                counts[zone_name] += 1
        return counts

    # ----- coordinates -------------------------------------------------

    def _to_pixels(self, point: Point) -> tuple[int, int]:
        """Convert a map position to a screen position.

        Args:
            point: (x, y) position on the map.

        Returns:
            (x, y) position in pixels.
        """
        x, y = point
        return (round(x * self.scale + self.offset_x),
                round(y * self.scale + self.offset_y))

    def _zone_position(self, name: str) -> Point:
        """Get the map position of a zone.

        Args:
            name: Name of the zone.

        Returns:
            (x, y) position of the zone on the map.
        """
        zone = self.network.zones[name]
        return (zone.x, zone.y)

    def _between(self, start: Point, end: Point, progress: float) -> Point:
        """Get the point at a given fraction of the way from start to end.

        Args:
            start: Starting point.
            end: Ending point.
            progress: Fraction of the way, between 0 and 1.

        Returns:
            The point in between.
        """
        return (start[0] + progress * (end[0] - start[0]),
                start[1] + progress * (end[1] - start[1]))

    # ----- main loop ---------------------------------------------------

    def run(self) -> None:
        """Play every turn, then keep showing the end until the user quits."""
        last_turn = len(self.turns) - 1
        while self._handle_events():
            finished = self.turn == last_turn and self.progress >= 1
            self._draw_frame(finished)
            self.clock.tick(FRAMES_PER_SECOND)
            if self.paused or finished:
                continue
            self.progress += TURN_PROGRESS_PER_FRAME * SPEEDS[self.speed_index]
            if self.progress >= 1:
                if self.turn < last_turn:
                    self.turn, self.progress = self.turn + 1, 0.0
                else:
                    self.progress = 1.0
        pygame.quit()

    def _handle_events(self) -> bool:
        """Handle the keyboard and the window events.

        Returns:
            False if the user wants to quit, True otherwise.
        """
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False
            if event.type != pygame.KEYDOWN:
                continue
            if event.key == pygame.K_q:
                return False
            if event.key == pygame.K_SPACE:
                self.paused = not self.paused
            elif event.key == pygame.K_r:
                self.turn, self.progress = 0, 0.0
            elif event.key == pygame.K_n:
                self.show_names = not self.show_names
            elif event.key in (pygame.K_PLUS, pygame.K_EQUALS,
                               pygame.K_KP_PLUS):
                self.speed_index = min(self.speed_index + 1, len(SPEEDS) - 1)
            elif event.key in (pygame.K_MINUS, pygame.K_KP_MINUS):
                self.speed_index = max(self.speed_index - 1, 0)
        return True

    # ----- drawing -----------------------------------------------------

    def _draw_frame(self, finished: bool) -> None:
        """Draw one frame of the animation.

        Args:
            finished: Whether every turn has been played.
        """
        counts = self.zone_counts[self.turn]
        if self.progress >= SHOW_NEW_COUNTS_FROM:
            counts = self.zone_counts[self.turn + 1]

        self.screen.fill(BACKGROUND)
        self._draw_grid()
        self._draw_connections(set() if finished
                               else self.used_connections[self.turn])
        for zone in self.network.zones.values():
            # names go below on even x, above on odd x, so that zones
            # side by side do not write their names on top of each other
            self._draw_zone(zone, counts[zone.name], zone.x % 2 == 0)
        self._draw_drones()
        self._draw_panel(counts[self.network.end.name], finished)
        hovered = self._zone_under_mouse()
        if hovered is not None:
            self._draw_tooltip(hovered, counts[hovered.name])
        pygame.display.flip()

    def _draw_grid(self) -> None:
        """Draw a faint grid, one line per map unit when it fits."""
        step = self.scale if self.scale >= 30 else self.scale * 5
        x = self.offset_x % step
        while x < WINDOW_WIDTH:
            if x > PANEL_WIDTH:
                pygame.draw.line(self.screen, GRID, (x, 0), (x, WINDOW_HEIGHT))
            x += step
        y = self.offset_y % step
        while y < WINDOW_HEIGHT:
            pygame.draw.line(self.screen, GRID, (PANEL_WIDTH, y),
                             (WINDOW_WIDTH, y))
            y += step

    def _draw_connections(self, active: set[str]) -> None:
        """Draw each connection; wider lines carry more drones per turn.

        Args:
            active: Names of the connections used during this turn, drawn
                highlighted on top of the others.
        """
        links = sorted(self.network.connections,
                       key=lambda link: link.name in active)
        for link in links:
            color = ACTIVE_CONNECTION if link.name in active else CONNECTION
            self._draw_thick_line(
                self._to_pixels(self._zone_position(link.zone_a)),
                self._to_pixels(self._zone_position(link.zone_b)),
                min(2 + 2 * link.capacity, 10),
                color,
            )

    def _draw_zone(self, zone: Zone, drones_inside: int,
                   name_below: bool) -> None:
        """Draw one zone with its type ring, drone count and name.

        The zone is a colored disc; priority and restricted zones get a
        ring, blocked zones a cross. Only the start and end names are
        written unless the user pressed N, so that big maps do not get
        crowded with labels.

        Args:
            zone: The zone to draw.
            drones_inside: Number of drones in the zone right now.
            name_below: Write the name below the zone (else above).
        """
        center = self._to_pixels((zone.x, zone.y))
        ring = TYPE_RINGS.get(zone.zone_type)
        if ring is not None:
            self._draw_ring(center, ZONE_RADIUS + RING_GAP + 3, 3, ring)
        self._draw_disc(center, ZONE_RADIUS + 2, ZONE_OUTLINE)
        if zone.is_blocked:
            self._draw_disc(center, ZONE_RADIUS, BLOCKED_FILL)
            reach = round(ZONE_RADIUS * 0.5)
            x, y = center
            self._draw_thick_line((x - reach, y - reach),
                                  (x + reach, y + reach), 4, BLOCKED_CROSS)
            self._draw_thick_line((x - reach, y + reach),
                                  (x + reach, y - reach), 4, BLOCKED_CROSS)
        else:
            fill = self._zone_color(zone)
            self._draw_disc(center, ZONE_RADIUS, fill)
            if zone.name in (self.network.start.name, self.network.end.name):
                label = str(drones_inside)
            else:
                label = f"{drones_inside}/{zone.max_drones}"
            self._draw_text(label, center, self.count_font,
                            self._readable_on(fill))

        is_end_point = zone.name in (self.network.start.name,
                                     self.network.end.name)
        if not self.show_names and not is_end_point:
            return
        shift = ZONE_RADIUS + RING_GAP + 14
        name_y = center[1] + shift if name_below else center[1] - shift
        self._draw_text(zone.name, (center[0], name_y), self.small_font,
                        MUTED_TEXT)

    def _zone_under_mouse(self) -> Zone | None:
        """Find the zone the mouse pointer is over.

        Returns:
            The closest zone under the pointer, or None if there is none.
        """
        mouse_x, mouse_y = pygame.mouse.get_pos()
        reach = ZONE_RADIUS + RING_GAP + 3
        closest: Zone | None = None
        closest_distance = float(reach)
        for zone in self.network.zones.values():
            x, y = self._to_pixels((zone.x, zone.y))
            distance = math.hypot(mouse_x - x, mouse_y - y)
            if distance <= closest_distance:
                closest, closest_distance = zone, distance
        return closest

    def _draw_tooltip(self, zone: Zone, drones_inside: int) -> None:
        """Draw a small box next to the mouse with a zone's details.

        Args:
            zone: The zone under the mouse.
            drones_inside: Number of drones in the zone right now.
        """
        if zone.name in (self.network.start.name, self.network.end.name):
            role = ("start" if zone.name == self.network.start.name
                    else "end")
            drones = f"drones: {drones_inside} ({role} zone, no limit)"
        else:
            drones = f"drones: {drones_inside} / {zone.max_drones}"
        lines = [(zone.name, self.panel_font, TEXT),
                 (f"type: {zone.zone_type}", self.small_font, MUTED_TEXT),
                 (drones, self.small_font, MUTED_TEXT)]
        surfaces = [font.render(text, True, color)
                    for text, font, color in lines]
        padding = 10
        width = max(surface.get_width() for surface in surfaces)
        width += 2 * padding
        height = sum(surface.get_height() + 4 for surface in surfaces)
        height += 2 * padding - 4

        mouse_x, mouse_y = pygame.mouse.get_pos()
        box = pygame.Rect(mouse_x + 16, mouse_y + 16, width, height)
        if box.right > WINDOW_WIDTH:
            box.right = mouse_x - 16
        if box.bottom > WINDOW_HEIGHT:
            box.bottom = mouse_y - 16
        pygame.draw.rect(self.screen, PANEL_BACKGROUND, box,
                         border_radius=6)
        pygame.draw.rect(self.screen, PANEL_BORDER, box, 2, border_radius=6)
        y = box.top + padding
        for surface in surfaces:
            self.screen.blit(surface, (box.left + padding, y))
            y += surface.get_height() + 4

    def _draw_drones(self) -> None:
        """Draw every drone on its way between two positions."""
        for positions in self.drone_positions:
            point = self._between(positions[self.turn],
                                  positions[self.turn + 1], self.progress)
            center = self._to_pixels(point)
            self.screen.blit(self.drone_image,
                             self.drone_image.get_rect(center=center))

    def _draw_panel(self, delivered: int, finished: bool) -> None:
        """Draw the information panel on the left of the window.

        Args:
            delivered: Number of drones already in the end zone.
            finished: Whether every turn has been played.
        """
        pygame.draw.rect(self.screen, PANEL_BACKGROUND,
                         (0, 0, PANEL_WIDTH, WINDOW_HEIGHT))
        pygame.draw.line(self.screen, PANEL_BORDER, (PANEL_WIDTH, 0),
                         (PANEL_WIDTH, WINDOW_HEIGHT), 2)
        left, right = 24, PANEL_WIDTH - 24

        self._draw_text_left("Fly-in", (left, 26), self.title_font, TEXT)
        if finished:
            status, color = "Finished", FINISHED
        elif self.paused:
            status, color = "Paused", PAUSED
        else:
            status, color = "Running", RUNNING
        self._draw_disc((left + 6, 85), 6, color)
        self._draw_text_left(status, (left + 20, 75), self.panel_font, color)

        total_turns = len(self.turns)
        self._draw_stat("Turn", f"{self.turn + 1} / {total_turns}", 115,
                        (self.turn + self.progress) / total_turns)
        self._draw_stat("Delivered", f"{delivered} / {self.network.nb_drones}",
                        180, delivered / self.network.nb_drones)
        speed = SPEEDS[self.speed_index]
        self._draw_text_left("Speed", (left, 245), self.panel_font,
                             MUTED_TEXT)
        self._draw_text_right(f"x{speed:g}", (right, 245), self.panel_font,
                              TEXT)

        self._draw_section("Controls", 295)
        controls = [("Space", "pause / resume"), ("+ / -", "speed"),
                    ("R", "restart"), ("N", "show / hide names"),
                    ("Mouse", "hover a zone"), ("Q", "quit")]
        for index, (key, action) in enumerate(controls):
            y = 325 + index * 22
            self._draw_text_left(key, (left, y), self.small_font, TEXT)
            self._draw_text_left(action, (left + 70, y), self.small_font,
                                 MUTED_TEXT)
        self._draw_legend(left, 480)

    def _draw_stat(self, label: str, value: str, top: int,
                   fraction: float) -> None:
        """Draw a label, its value and a progress bar under them.

        Args:
            label: Name of the value, on the left.
            value: The value, on the right.
            top: Y position, in pixels.
            fraction: How full the bar is, between 0 and 1.
        """
        left, right = 24, PANEL_WIDTH - 24
        self._draw_text_left(label, (left, top), self.panel_font, MUTED_TEXT)
        self._draw_text_right(value, (right, top), self.panel_font, TEXT)
        bar = pygame.Rect(left, top + 28, right - left, 8)
        pygame.draw.rect(self.screen, PANEL_BORDER, bar, border_radius=4)
        filled = bar.copy()
        filled.width = round(bar.width * max(0.0, min(fraction, 1.0)))
        if filled.width > 0:
            pygame.draw.rect(self.screen, ACTIVE_CONNECTION, filled,
                             border_radius=4)

    def _draw_section(self, title: str, top: int) -> None:
        """Draw a section title with a separator line above it.

        Args:
            title: The section title.
            top: Y position, in pixels.
        """
        pygame.draw.line(self.screen, PANEL_BORDER, (24, top - 12),
                         (PANEL_WIDTH - 24, top - 12))
        self._draw_text_left(title, (24, top), self.panel_font, TEXT)

    def _draw_legend(self, left: int, top: int) -> None:
        """Explain the zone rings, the numbers and the lines.

        Args:
            left: X position of the legend, in pixels.
            top: Y position of the legend, in pixels.
        """
        self._draw_section("Legend", top)
        items: list[tuple[str, Color | None, bool]] = [
            ("normal zone", None, False),
            ("priority zone", TYPE_RINGS["priority"], False),
            ("restricted zone (2 turns)", TYPE_RINGS["restricted"], False),
            ("blocked zone", None, True),
        ]
        for index, (text, ring, blocked) in enumerate(items):
            center = (left + 10, top + 42 + index * 30)
            if ring is not None:
                self._draw_ring(center, 12, 2, ring)
            self._draw_disc(center, 8, BLOCKED_FILL if blocked else MUTED_TEXT)
            self._draw_text_left(text, (left + 32, center[1] - 8),
                                 self.small_font, TEXT)

        notes_top = top + 42 + len(items) * 30
        self._draw_thick_line((left, notes_top), (left + 20, notes_top), 4,
                              ACTIVE_CONNECTION)
        self._draw_text_left("connection used this turn",
                             (left + 32, notes_top - 8), self.small_font, TEXT)
        notes = ["n/max: drones in zone / capacity",
                 "wider line: higher link capacity"]
        for index, note in enumerate(notes):
            self._draw_text_left(note, (left, notes_top + 22 + index * 20),
                                 self.small_font, MUTED_TEXT)

    # ----- small drawing helpers ---------------------------------------

    def _zone_color(self, zone: Zone) -> Color:
        """Get the fill color of a zone from its 'color' metadata.

        Known names use the theme's shade; other valid pygame color names
        are used as they are; anything else is drawn gray.

        Args:
            zone: The zone.

        Returns:
            The (r, g, b) fill color.
        """
        name = zone.color.lower()
        if name in ZONE_PALETTE:
            return ZONE_PALETTE[name]
        try:
            color = pygame.Color(name)
        except ValueError:
            return UNKNOWN_COLOR
        return (color.r, color.g, color.b)

    def _readable_on(self, fill: Color) -> Color:
        """Choose dark or light text, whichever is readable on a color.

        Args:
            fill: Background color of the text.

        Returns:
            Dark text for light colors, light text for dark ones.
        """
        red, green, blue = fill
        brightness = 0.299 * red + 0.587 * green + 0.114 * blue
        return ZONE_OUTLINE if brightness > 150 else TEXT

    def _draw_disc(self, center: tuple[int, int], radius: int,
                   color: Color) -> None:
        """Draw a filled circle with smooth edges.

        Args:
            center: Center, in pixels.
            radius: Radius, in pixels.
            color: Fill color.
        """
        x, y = center
        pygame.gfxdraw.filled_circle(self.screen, x, y, radius, color)
        pygame.gfxdraw.aacircle(self.screen, x, y, radius, color)

    def _draw_ring(self, center: tuple[int, int], radius: int, width: int,
                   color: Color) -> None:
        """Draw a circle outline with smooth edges.

        Args:
            center: Center, in pixels.
            radius: Outer radius, in pixels.
            width: Thickness, in pixels.
            color: Outline color.
        """
        x, y = center
        pygame.draw.circle(self.screen, color, center, radius, width)
        pygame.gfxdraw.aacircle(self.screen, x, y, radius, color)
        pygame.gfxdraw.aacircle(self.screen, x, y, radius - width + 1, color)

    def _draw_thick_line(self, start: tuple[int, int], end: tuple[int, int],
                         width: int, color: Color) -> None:
        """Draw a line of any width with smooth edges.

        The line is drawn as a thin rectangle (a 4-point polygon).

        Args:
            start: First end, in pixels.
            end: Second end, in pixels.
            width: Thickness, in pixels.
            color: Line color.
        """
        dx, dy = end[0] - start[0], end[1] - start[1]
        length = math.hypot(dx, dy)
        if length == 0:
            return
        # half-width vector, perpendicular to the line
        nx, ny = -dy / length * width / 2, dx / length * width / 2
        corners = [(round(start[0] + nx), round(start[1] + ny)),
                   (round(end[0] + nx), round(end[1] + ny)),
                   (round(end[0] - nx), round(end[1] - ny)),
                   (round(start[0] - nx), round(start[1] - ny))]
        pygame.gfxdraw.filled_polygon(self.screen, corners, color)
        pygame.gfxdraw.aapolygon(self.screen, corners, color)

    def _draw_text(self, text: str, center: tuple[int, int],
                   font: pygame.font.Font, color: Color) -> None:
        """Write a label centered on a point.

        Args:
            text: The label.
            center: Center of the label, in pixels.
            font: Font to use.
            color: Text color.
        """
        surface = font.render(text, True, color)
        self.screen.blit(surface, surface.get_rect(center=center))

    def _draw_text_left(self, text: str, top_left: tuple[int, int],
                        font: pygame.font.Font, color: Color) -> None:
        """Write a label starting at a point.

        Args:
            text: The label.
            top_left: Top-left corner of the label, in pixels.
            font: Font to use.
            color: Text color.
        """
        self.screen.blit(font.render(text, True, color), top_left)

    def _draw_text_right(self, text: str, top_right: tuple[int, int],
                         font: pygame.font.Font, color: Color) -> None:
        """Write a label ending at a point.

        Args:
            text: The label.
            top_right: Top-right corner of the label, in pixels.
            font: Font to use.
            color: Text color.
        """
        surface = font.render(text, True, color)
        self.screen.blit(surface, surface.get_rect(topright=top_right))
