"""Atomic JSON save/load manager (version 3, preserves seeded RNG and floor layout)."""

from __future__ import annotations

import json
import os
import random
from pathlib import Path
from typing import Any, Dict, Tuple

from core.config import SAVE_FILE, SAVE_VERSION, generate_seed
from core.data_loader import GameData
from core.dungeon import DungeonFloor
from core.economy import ShopSystem
from core.entities import Player


class SaveManager:
    """Reads and writes game state safely via temp-file atomic replace."""

    @staticmethod
    def _encode_rng_state(state: Tuple[Any, ...]) -> list[Any]:
        return [state[0], list(state[1]), state[2]]

    @staticmethod
    def _decode_rng_state(raw: list[Any]) -> Tuple[Any, ...]:
        return (raw[0], tuple(raw[1]), raw[2])

    @staticmethod
    def exists(save_path: Path = SAVE_FILE) -> bool:
        return save_path.exists()

    @staticmethod
    def save(
        player: Player,
        floor: DungeonFloor,
        shop_cache: Dict[int, ShopSystem],
        seed: str,
        rng: random.Random,
        save_path: Path = SAVE_FILE,
    ) -> None:
        payload = {
            "version": SAVE_VERSION,
            "seed": seed,
            "rng_state": SaveManager._encode_rng_state(rng.getstate()),
            "floor_number": floor.floor_number,
            "floor": floor.to_dict(),
            "shops": {str(fnum): shop.to_dict() for fnum, shop in shop_cache.items()},
            "player": player.to_dict(),
        }
        tmp_path = save_path.with_suffix(".tmp")
        tmp_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        os.replace(tmp_path, save_path)

    @staticmethod
    def load(
        data: GameData,
        save_path: Path = SAVE_FILE,
    ) -> Tuple[Player, DungeonFloor, Dict[int, ShopSystem], str, random.Random, bool]:
        if not save_path.exists():
            raise FileNotFoundError("No save file found.")
        payload = json.loads(save_path.read_text(encoding="utf-8"))
        player = Player.from_dict(payload["player"], data)
        version = int(payload.get("version", 1))
        seed = str(payload.get("seed") or generate_seed())
        rng = random.Random(seed)

        if "rng_state" in payload:
            try:
                rng.setstate(SaveManager._decode_rng_state(payload["rng_state"]))
            except Exception:
                rng = random.Random(f"{seed}:{payload.get('floor_number', 1)}")

        if version >= 2 and "floor" in payload:
            floor = DungeonFloor.from_dict(payload["floor"], data)
            shop_cache = {
                int(fnum): ShopSystem.from_dict(sdata, data)
                for fnum, sdata in payload.get("shops", {}).items()
            }
            return player, floor, shop_cache, seed, rng, False

        floor_num = int(payload.get("floor_number", 1))
        return player, DungeonFloor(floor_num, data=data, rng=rng), {}, seed, rng, True
