"""Loads and validates all external JSON catalogs into a typed GameData registry."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Tuple

from core.config import Element, ItemType, Rarity
from core.models import (
    CraftingRecipe,
    ElementalCombo,
    EnemyTemplate,
    FloorBiome,
    Item,
    Quest,
    Relic,
    Skill,
    StatusEffect,
)

DEFAULT_DATA_DIR = Path(__file__).resolve().parent.parent / "data"


@dataclass(frozen=True)
class GameData:
    biomes: Dict[int, FloorBiome]
    classes: Dict[str, Dict[str, Any]]
    element_chart: Dict[Tuple[Element, Element], float]
    elemental_combos: Dict[Tuple[Element, str], ElementalCombo]
    skills: Dict[str, Skill]
    relics: Dict[str, Relic]
    items: Dict[str, Item]
    recipes: List[CraftingRecipe]
    quests: List[Quest]
    mobs: List[EnemyTemplate]
    bosses: List[EnemyTemplate]

    def create_default_quests(self) -> List[Quest]:
        return [q.copy() for q in self.quests]


def _read_json(data_dir: Path, filename: str) -> Any:
    path = data_dir / filename
    return json.loads(path.read_text(encoding="utf-8"))


def load_game_data(data_dir: Path = DEFAULT_DATA_DIR) -> GameData:
    raw_biomes = _read_json(data_dir, "biomes.json")
    biomes: Dict[int, FloorBiome] = {}
    for b in raw_biomes:
        biome = FloorBiome(
            floor_number=int(b["floor_number"]),
            name=str(b["name"]),
            subtitle=str(b["subtitle"]),
            theme_color=str(b["theme_color"]),
            grid_size=int(b["grid_size"]),
            room_density=float(b["room_density"]),
            favored_element=Element[b["favored_element"]],
            trap_name=str(b["trap_name"]),
            trap_status=StatusEffect.from_dict(b.get("trap_status")),
            trap_mp_drain=int(b.get("trap_mp_drain", 0)),
            extra_shrines=int(b.get("extra_shrines", 0)),
            extra_treasures=int(b.get("extra_treasures", 0)),
        )
        biomes[biome.floor_number] = biome

    raw_classes = _read_json(data_dir, "classes.json")
    classes: Dict[str, Dict[str, Any]] = {}
    for role, cfg in raw_classes.items():
        classes[role] = {
            **cfg,
            "unlocks": {int(lvl): sid for lvl, sid in cfg.get("unlocks", {}).items()},
        }

    raw_rules = _read_json(data_dir, "combat_rules.json")
    element_chart: Dict[Tuple[Element, Element], float] = {
        (Element[row["attack"]], Element[row["defense"]]): float(row["multiplier"])
        for row in raw_rules["element_chart"]
    }
    elemental_combos: Dict[Tuple[Element, str], ElementalCombo] = {}
    for row in raw_rules["elemental_combos"]:
        combo = ElementalCombo(
            attack_element=Element[row["attack_element"]],
            target_status=str(row["target_status"]),
            name=str(row["name"]),
            bonus_mult=float(row["bonus_mult"]),
            consume=bool(row["consume"]),
            note=str(row["note"]),
            apply_status=StatusEffect.from_dict(row.get("apply_status")),
            mp_refund=int(row.get("mp_refund", 0)),
            extend_poison=int(row.get("extend_poison", 0)),
        )
        elemental_combos[(combo.attack_element, combo.target_status)] = combo

    raw_skills = _read_json(data_dir, "skills.json")
    skills: Dict[str, Skill] = {}
    for row in raw_skills:
        sk = Skill(
            skill_id=str(row["skill_id"]),
            name=str(row["name"]),
            description=str(row["description"]),
            mp_cost=int(row["mp_cost"]),
            power_multiplier=float(row["power_multiplier"]),
            element=Element[row.get("element", "PHYSICAL")],
            cooldown=int(row.get("cooldown", 0)),
            heal_amount=int(row.get("heal_amount", 0)),
            status_effect=StatusEffect.from_dict(row.get("status_effect")),
            status_chance=float(row.get("status_chance", 0.0)),
            self_buff=bool(row.get("self_buff", False)),
        )
        skills[sk.skill_id] = sk

    raw_relics = _read_json(data_dir, "relics.json")
    relics: Dict[str, Relic] = {}
    for row in raw_relics:
        rel = Relic(
            relic_id=str(row["relic_id"]),
            name=str(row["name"]),
            description=str(row["description"]),
            atk_bonus=int(row.get("atk_bonus", 0)),
            def_bonus=int(row.get("def_bonus", 0)),
            hp_bonus=int(row.get("hp_bonus", 0)),
            mp_bonus=int(row.get("mp_bonus", 0)),
            crit_bonus=float(row.get("crit_bonus", 0.0)),
            lifesteal_pct=float(row.get("lifesteal_pct", 0.0)),
            mp_on_kill=int(row.get("mp_on_kill", 0)),
            combo_bonus=float(row.get("combo_bonus", 0.0)),
            combo_mp_restore=int(row.get("combo_mp_restore", 0)),
        )
        relics[rel.relic_id] = rel

    raw_items = _read_json(data_dir, "items.json")
    items: Dict[str, Item] = {}
    for row in raw_items:
        item = Item(
            item_id=str(row["item_id"]),
            name=str(row["name"]),
            item_type=ItemType[row["item_type"]],
            rarity=Rarity[row["rarity"]],
            price=int(row["price"]),
            description=str(row["description"]),
            atk_bonus=int(row.get("atk_bonus", 0)),
            def_bonus=int(row.get("def_bonus", 0)),
            hp_bonus=int(row.get("hp_bonus", 0)),
            mp_bonus=int(row.get("mp_bonus", 0)),
            crit_bonus=float(row.get("crit_bonus", 0.0)),
            heal_hp=int(row.get("heal_hp", 0)),
            heal_mp=int(row.get("heal_mp", 0)),
            element=Element[row.get("element", "PHYSICAL")],
        )
        items[item.item_id] = item

    raw_recipes = _read_json(data_dir, "recipes.json")
    recipes = [
        CraftingRecipe(
            recipe_id=str(row["recipe_id"]),
            result_item_id=str(row["result_item_id"]),
            ingredients={str(k): int(v) for k, v in row["ingredients"].items()},
            gold_cost=int(row.get("gold_cost", 0)),
        )
        for row in raw_recipes
    ]

    raw_quests = _read_json(data_dir, "quests.json")
    quests = [
        Quest(
            quest_id=str(row["quest_id"]),
            title=str(row["title"]),
            description=str(row["description"]),
            target_type=str(row["target_type"]),
            target_key=str(row["target_key"]),
            goal=int(row["goal"]),
            reward_gold=int(row["reward_gold"]),
            reward_xp=int(row["reward_xp"]),
            reward_item_id=row.get("reward_item_id"),
        )
        for row in raw_quests
    ]

    raw_enemies = _read_json(data_dir, "enemies.json")

    def _parse_enemy(row: Dict[str, Any], is_boss: bool) -> EnemyTemplate:
        return EnemyTemplate(
            enemy_id=str(row["enemy_id"]),
            name=str(row["name"]),
            max_hp=int(row["max_hp"]),
            atk=int(row["atk"]),
            defense=int(row["defense"]),
            xp_reward=int(row["xp_reward"]),
            gold_reward=int(row["gold_reward"]),
            element=Element[row["element"]],
            skills=tuple(str(s) for s in row.get("skills", [])),
            loot_table=tuple((str(iid), float(ch)) for iid, ch in row.get("loot_table", [])),
            is_boss=is_boss,
        )

    mobs = [_parse_enemy(r, False) for r in raw_enemies["mobs"]]
    bosses = [_parse_enemy(r, True) for r in raw_enemies["bosses"]]

    return GameData(
        biomes=biomes,
        classes=classes,
        element_chart=element_chart,
        elemental_combos=elemental_combos,
        skills=skills,
        relics=relics,
        items=items,
        recipes=recipes,
        quests=quests,
        mobs=mobs,
        bosses=bosses,
    )
