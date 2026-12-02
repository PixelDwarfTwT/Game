"""Core constants, enums, custom exceptions, and pure utility helpers."""

from __future__ import annotations

import random
import string
import time
from collections import deque
from enum import Enum
from pathlib import Path
from typing import List


SAVE_FILE = Path(__file__).resolve().parent.parent / "iron_spire_save.json"
SAVE_VERSION = 3
MAX_FLOORS = 5
MAX_INVENTORY_SLOTS = 20
DEFENSE_SCALE = 3.0
GUARD_DAMAGE_MULT = 0.65


class ItemType(Enum):
    CONSUMABLE = "Consumable"
    WEAPON = "Weapon"
    ARMOR = "Armor"
    ACCESSORY = "Accessory"
    MATERIAL = "Material"


class Rarity(Enum):
    COMMON = ("Common", "white", 1.0)
    UNCOMMON = ("Uncommon", "green", 1.3)
    RARE = ("Rare", "cyan", 1.7)
    EPIC = ("Epic", "magenta", 2.3)
    LEGENDARY = ("Legendary", "yellow", 3.2)

    def __init__(self, label: str, color_key: str, multiplier: float) -> None:
        self.label = label
        self.color_key = color_key
        self.multiplier = multiplier


class Element(Enum):
    PHYSICAL = "Physical"
    FIRE = "Fire"
    ICE = "Ice"
    LIGHTNING = "Lightning"
    SHADOW = "Shadow"


class TileType(Enum):
    WALL = "#"
    EMPTY = "."
    START = "S"
    ENEMY = "E"
    TREASURE = "T"
    MERCHANT = "M"
    CAMPFIRE = "C"
    SHRINE = "H"
    TRAP = "^"
    BOSS = "B"
    STAIRS = ">"


class GameError(Exception):
    """Base exception for domain-specific game errors."""


class InsufficientGoldError(GameError):
    """Raised when a player tries to buy or offer more gold than they hold."""


class InventoryFullError(GameError):
    """Raised when adding an item exceeds backpack capacity."""


class ActionFailedError(GameError):
    """Raised when an invalid combat, equipment, or crafting action occurs."""


def clamp(value: int, low: int, high: int) -> int:
    return max(low, min(high, value))


def generate_seed(length: int = 8) -> str:
    alphabet = string.ascii_uppercase + string.digits
    return "".join(random.choice(alphabet) for _ in range(length))


class EventLogger:
    """Rolling event history kept completely independent of any UI."""

    def __init__(self, max_entries: int = 50) -> None:
        self._entries: deque[str] = deque(maxlen=max_entries)

    def record(self, message: str) -> None:
        timestamp = time.strftime("%H:%M:%S")
        self._entries.append(f"[{timestamp}] {message}")

    def recent(self, count: int = 12) -> List[str]:
        return list(self._entries)[-count:]
