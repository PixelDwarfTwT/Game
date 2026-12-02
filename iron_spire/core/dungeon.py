"""Procedural, seeded biome floor generator (pure grid state, zero rendering)."""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from core.config import MAX_FLOORS, TileType
from core.data_loader import GameData


@dataclass
class Room:
    x: int
    y: int
    tile: TileType = TileType.WALL
    visited: bool = False
    cleared: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "x": self.x,
            "y": self.y,
            "tile": self.tile.name,
            "visited": self.visited,
            "cleared": self.cleared,
        }

    @classmethod
    def from_dict(cls, raw: Dict[str, Any]) -> Room:
        return cls(
            x=int(raw["x"]),
            y=int(raw["y"]),
            tile=TileType[raw["tile"]],
            visited=bool(raw["visited"]),
            cleared=bool(raw["cleared"]),
        )


class DungeonFloor:
    """Connected grid of rooms tuned by biome parameters."""

    def __init__(
        self,
        floor_number: int,
        data: GameData,
        rng: Optional[random.Random] = None,
        generate: bool = True,
    ) -> None:
        self.floor_number = floor_number
        self.biome = data.biomes[min(floor_number, MAX_FLOORS)]
        self.size = self.biome.grid_size
        self.grid: List[List[Room]] = [
            [Room(x, y, TileType.WALL) for x in range(self.size)] for y in range(self.size)
        ]
        self.player_pos: Tuple[int, int] = (self.size // 2, self.size // 2)
        self.boss_pos: Tuple[int, int] = (0, 0)
        self.boss_defeated: bool = False
        if generate:
            self._generate(rng or random.Random())

    def _generate(self, rng: random.Random) -> None:
        sx, sy = self.player_pos
        carved: List[Tuple[int, int]] = [(sx, sy)]
        self.grid[sy][sx].tile = TileType.START
        self.grid[sy][sx].visited = True
        self.grid[sy][sx].cleared = True

        target_rooms = int(self.size * self.size * self.biome.room_density)
        directions = [(0, -1), (0, 1), (-1, 0), (1, 0)]
        attempts = 0
        while len(carved) < target_rooms and attempts < 600:
            attempts += 1
            cx, cy = rng.choice(carved)
            dx, dy = rng.choice(directions)
            nx, ny = cx + dx, cy + dy
            if 0 <= nx < self.size and 0 <= ny < self.size:
                if (nx, ny) not in carved:
                    carved.append((nx, ny))
                    self.grid[ny][nx].tile = TileType.EMPTY

        other_rooms = [pos for pos in carved if pos != self.player_pos]
        other_rooms.sort(key=lambda p: abs(p[0] - sx) + abs(p[1] - sy), reverse=True)
        self.boss_pos = other_rooms.pop(0)
        bx, by = self.boss_pos
        self.grid[by][bx].tile = TileType.BOSS

        rng.shuffle(other_rooms)
        placements = [
            (TileType.MERCHANT, 1),
            (TileType.CAMPFIRE, 1),
            (TileType.SHRINE, 1 + self.biome.extra_shrines),
            (TileType.TREASURE, 2 + self.biome.extra_treasures),
            (TileType.TRAP, 2),
            (TileType.ENEMY, max(4, len(other_rooms) // 2)),
        ]
        for tile_type, count in placements:
            for _ in range(count):
                if not other_rooms:
                    break
                rx, ry = other_rooms.pop()
                self.grid[ry][rx].tile = tile_type

        self.reveal_adjacent()

    def current_room(self) -> Room:
        px, py = self.player_pos
        return self.grid[py][px]

    def reveal_adjacent(self) -> None:
        px, py = self.player_pos
        for dx, dy in [(0, 0), (0, -1), (0, 1), (-1, 0), (1, 0)]:
            nx, ny = px + dx, py + dy
            if 0 <= nx < self.size and 0 <= ny < self.size:
                self.grid[ny][nx].visited = True

    def can_move(self, dx: int, dy: int) -> bool:
        nx = self.player_pos[0] + dx
        ny = self.player_pos[1] + dy
        if not (0 <= nx < self.size and 0 <= ny < self.size):
            return False
        return self.grid[ny][nx].tile != TileType.WALL

    def move(self, dx: int, dy: int) -> Room:
        self.player_pos = (self.player_pos[0] + dx, self.player_pos[1] + dy)
        room = self.current_room()
        room.visited = True
        self.reveal_adjacent()
        return room

    def unlock_stairs(self) -> None:
        self.boss_defeated = True
        bx, by = self.boss_pos
        self.grid[by][bx].tile = TileType.STAIRS
        self.grid[by][bx].cleared = True

    def to_dict(self) -> Dict[str, Any]:
        return {
            "floor_number": self.floor_number,
            "size": self.size,
            "player_pos": list(self.player_pos),
            "boss_pos": list(self.boss_pos),
            "boss_defeated": self.boss_defeated,
            "grid": [[room.to_dict() for room in row] for row in self.grid],
        }

    @classmethod
    def from_dict(cls, raw: Dict[str, Any], data: GameData) -> DungeonFloor:
        floor = cls(floor_number=int(raw["floor_number"]), data=data, generate=False)
        floor.size = int(raw["size"])
        floor.player_pos = (int(raw["player_pos"][0]), int(raw["player_pos"][1]))
        floor.boss_pos = (int(raw["boss_pos"][0]), int(raw["boss_pos"][1]))
        floor.boss_defeated = bool(raw["boss_defeated"])
        floor.grid = [[Room.from_dict(cell) for cell in row] for row in raw["grid"]]
        return floor
