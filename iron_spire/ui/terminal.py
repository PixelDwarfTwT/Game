"""ANSI color helpers, progress bars, and safe terminal input prompts."""

from __future__ import annotations

import sys
from typing import Dict, List

from core.models import Item


class Color:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    RED = "\033[91m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    BLUE = "\033[94m"
    MAGENTA = "\033[95m"
    CYAN = "\033[96m"
    WHITE = "\033[97m"

    ENABLED = bool(getattr(sys.stdout, "isatty", lambda: False)())

    BY_NAME: Dict[str, str] = {
        "red": RED,
        "green": GREEN,
        "yellow": YELLOW,
        "blue": BLUE,
        "magenta": MAGENTA,
        "cyan": CYAN,
        "white": WHITE,
        "dim": DIM,
    }

    @classmethod
    def from_name(cls, name: str) -> str:
        return cls.BY_NAME.get(name.lower(), cls.WHITE)

    @classmethod
    def wrap(cls, text: str, *codes: str) -> str:
        if not cls.ENABLED:
            return text
        return f"{''.join(codes)}{text}{cls.RESET}"


def colored_item_name(item: Item) -> str:
    return Color.wrap(item.name, Color.from_name(item.rarity.color_key), Color.BOLD)


def divider(char: str = "-", length: int = 60, color: str = Color.DIM) -> str:
    return Color.wrap(char * length, color)


def progress_bar(current: int, maximum: int, width: int = 20, color: str = Color.GREEN) -> str:
    maximum = max(1, maximum)
    ratio = max(0.0, min(1.0, current / maximum))
    filled = int(round(ratio * width))
    bar = "#" * filled + "-" * (width - filled)
    return f"[{Color.wrap(bar, color)}] {current}/{maximum}"


def prompt_int(prompt: str, min_val: int, max_val: int) -> int:
    while True:
        raw = input(prompt).strip()
        try:
            val = int(raw)
        except ValueError:
            print(Color.wrap("Please enter a valid whole number.", Color.RED))
            continue
        if min_val <= val <= max_val:
            return val
        print(Color.wrap(f"Enter a number between {min_val} and {max_val}.", Color.RED))


def prompt_choice(prompt: str, valid_options: List[str]) -> str:
    valid_lower = [opt.lower() for opt in valid_options]
    while True:
        choice = input(prompt).strip().lower()
        if choice in valid_lower:
            return choice
        print(Color.wrap(f"Invalid option. Choose from: {', '.join(valid_options)}", Color.RED))
