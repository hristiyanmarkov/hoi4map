"""Refresh active state details from HOI4's installed 1936 state history.

Usage:
    python tools/update_hoi4_state_data.py "F:/SteamLibrary/steamapps/common/Hearts of Iron IV"

The game's state history is the source of truth for manpower, ownership,
resources, buildings, victory points, categories, and provinces. Values are
read from the base state history; conditional DLC branches are not simulated.
"""

from __future__ import annotations

import html
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import update_hoi4_map as map_update


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_GAME = map_update.DEFAULT_GAME
RESOURCE_FILE = ROOT / "resources/resources.json"

RESOURCE_KEYS = {
    "oil": "Base_Oil",
    "aluminium": "Base_Alum",
    "aluminum": "Base_Alum",
    "rubber": "Base_Rubber",
    "tungsten": "Base_Tungsten",
    "steel": "Base_Steel",
    "chromium": "Base_Chrome",
}
RESOURCE_ORDER = [
    "Base_Oil",
    "Base_Alum",
    "Base_Rubber",
    "Base_Tungsten",
    "Base_Steel",
    "Base_Chrome",
]
BUILDING_KEYS = {
    "infrastructure",
    "arms_factory",
    "industrial_complex",
    "dockyard",
    "air_base",
    "naval_base",
}


def skip_space_and_comments(text: str, position: int) -> int:
    while position < len(text):
        if text[position].isspace():
            position += 1
        elif text[position] == "#":
            newline = text.find("\n", position)
            position = len(text) if newline < 0 else newline + 1
        else:
            break
    return position


def read_quoted(text: str, position: int) -> tuple[str, int]:
    position += 1
    result = []
    while position < len(text):
        char = text[position]
        if char == "\\" and position + 1 < len(text):
            result.append(text[position + 1])
            position += 2
        elif char == '"':
            return "".join(result), position + 1
        else:
            result.append(char)
            position += 1
    return "".join(result), position


def read_block(text: str, opening: int) -> tuple[str, int]:
    depth = 1
    position = opening + 1
    in_string = False
    escaped = False
    in_comment = False
    while position < len(text):
        char = text[position]
        if in_comment:
            if char in "\r\n":
                in_comment = False
        elif in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
        elif char == "#":
            in_comment = True
        elif char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return text[opening + 1:position], position + 1
        position += 1
    raise ValueError("Unclosed brace in HOI4 state file")


def assignments(block: str) -> list[tuple[str, str | None]]:
    """Return direct key/value assignments, skipping nested values as units."""
    result: list[tuple[str, str | None]] = []
    position = 0
    while position < len(block):
        position = skip_space_and_comments(block, position)
        if position >= len(block) or block[position] == "}":
            break

        if block[position] == '"':
            key, position = read_quoted(block, position)
        else:
            key_start = position
            while position < len(block) and not block[position].isspace() and block[position] not in "={}#":
                position += 1
            if position == key_start:
                position += 1
                continue
            key = block[key_start:position]

        position = skip_space_and_comments(block, position)
        if position >= len(block) or block[position] != "=":
            # Bare values occur in province/VP lists; they are not assignments.
            if position < len(block):
                if block[position] == '"':
                    _, position = read_quoted(block, position)
                else:
                    while position < len(block) and not block[position].isspace() and block[position] not in "{}#":
                        position += 1
            continue

        position = skip_space_and_comments(block, position + 1)
        if position >= len(block):
            result.append((key, None))
            break
        if block[position] == "{":
            value, position = read_block(block, position)
        elif block[position] == '"':
            value, position = read_quoted(block, position)
        else:
            value_start = position
            while position < len(block) and not block[position].isspace() and block[position] not in "}#":
                position += 1
            value = block[value_start:position]
        result.append((key, value))
    return result


def values_for(items: list[tuple[str, str | None]], key: str) -> list[str | None]:
    return [value for item_key, value in items if item_key == key]


def number(value: str | None, default: int = 0) -> int | float:
    if value is None:
        return default
    parsed = float(value)
    return int(parsed) if parsed.is_integer() else parsed


def format_number(value: int | float) -> str:
    return f"{value:,}" if isinstance(value, int) else f"{value:,.1f}".rstrip("0").rstrip(".")


def collect_buildings(block: str) -> dict[str, int | float]:
    totals: defaultdict[str, int | float] = defaultdict(int)
    for key, value in assignments(block):
        if key in BUILDING_KEYS and value is not None and not value.startswith("{"):
            totals[key] += number(value)
        elif value is not None:
            try:
                float(value)
            except ValueError:
                nested = collect_buildings(value)
                for building, amount in nested.items():
                    totals[building] += amount
    return dict(totals)


def parse_victory_points(blocks: list[str | None]) -> int:
    total = 0
    for block in blocks:
        if not block:
            continue
        clean = re.sub(r"(?m)#.*$", "", block)
        values = re.findall(r"(?<![\w.])-?\d+(?:\.\d+)?", clean)
        total += sum(int(float(values[index])) for index in range(1, len(values), 2))
    return total


def country_names(game: Path) -> dict[str, str]:
    result: dict[str, str] = {}
    for path in (game / "localisation/english").glob("*countries*_l_english.yml"):
        text = path.read_text(encoding="utf-8-sig", errors="replace")
        result.update({tag: name for tag, name in re.findall(r'(?m)^\s*([A-Z0-9]{2,5}):\s*"([^"]+)"', text)})
    return result


def state_data(game: Path, names: dict[int, str]) -> dict[str, dict]:
    country_lookup = country_names(game)
    data: dict[str, dict] = {}
    for path in (game / "history/states").glob("*.txt"):
        text = path.read_text(encoding="utf-8-sig", errors="replace")
        state_match = re.search(r"(?m)^\s*state\s*=\s*\{", text)
        if not state_match:
            continue
        root_block, _ = read_block(text, text.find("{", state_match.start()))
        root = assignments(root_block)
        id_value = values_for(root, "id")
        if not id_value:
            continue
        state_id = int(id_value[0] or 0)
        if state_id not in names:
            raise RuntimeError(f"State {state_id} has no current localized name")

        history_values = values_for(root, "history")
        history = assignments(history_values[0] or "") if history_values else []
        owner_values = values_for(history, "owner")
        owner_tag = owner_values[0] or "" if owner_values else ""
        cores = [str(value) for value in values_for(history, "add_core_of") if value]

        resources: dict[str, int | float] = {field: 0 for field in RESOURCE_ORDER}
        resource_blocks = values_for(root, "resources")
        if resource_blocks:
            for key, value in assignments(resource_blocks[0] or ""):
                field = RESOURCE_KEYS.get(key.lower())
                if field:
                    resources[field] += number(value)

        buildings: dict[str, int | float] = defaultdict(int)
        for building_block in values_for(history, "buildings"):
            if building_block:
                for key, amount in collect_buildings(building_block).items():
                    buildings[key] += amount

        category_values = values_for(root, "state_category")
        manpower_values = values_for(root, "manpower")
        provinces_values = values_for(root, "provinces")
        province_count = len(re.findall(r"\d+", re.sub(r"(?m)#.*$", "", provinces_values[0] or ""))) if provinces_values else 0
        country = country_lookup.get(owner_tag, owner_tag)
        status = "Unowned" if not owner_tag else "Core" if owner_tag in cores else "Non-core"
        values = [resources[field] for field in RESOURCE_ORDER]
        total_factories = sum(buildings.get(key, 0) for key in ("arms_factory", "industrial_complex", "dockyard"))
        manpower = number(manpower_values[0] if manpower_values else None)
        vp = parse_victory_points(values_for(history, "victory_points"))
        name = names[state_id]

        tooltip_rows = [
            (
                f'<td><img src="./resources/Population.png" width="20">Manpower: {format_number(manpower)}</td>',
                f'<td>Total Factories: {format_number(total_factories)}</td>',
                f'<td><img src="./resources/Oil.png" width="20">Oil: {format_number(resources["Base_Oil"])}</td>',
            ),
            (
                f'<td><img src="./resources/VP.png" width="20">VP: {vp}</td>',
                f'<td><img src="./resources/Civilian_factory.png" width="20">Civ. Factories: {format_number(buildings.get("industrial_complex", 0))}</td>',
                f'<td><img src="./resources/Aluminum.png" width="20">Aluminum: {format_number(resources["Base_Alum"])}</td>',
            ),
            (
                f'<td>State Status: {html.escape(status)}</td>',
                f'<td><img src="./resources/Military_factory.png" width="20">Mil. Factories: {format_number(buildings.get("arms_factory", 0))}</td>',
                f'<td><img src="./resources/Rubber.png" width="20">Rubber: {format_number(resources["Base_Rubber"])}</td>',
            ),
            (
                f'<td>Provinces: {province_count}</td>',
                f'<td><img src="./resources/Naval_dockyard.png" width="20">Naval Dockyards: {format_number(buildings.get("dockyard", 0))}</td>',
                f'<td><img src="./resources/Tungsten.png" width="20">Tungsten: {format_number(resources["Base_Tungsten"])}</td>',
            ),
            (
                f'<td>Category: {html.escape(str(category_values[0] if category_values else "unknown"))}</td>',
                f'<td><img src="./resources/Infrastructure.png" width="20">Infrastructure: {format_number(buildings.get("infrastructure", 0))}</td>',
                f'<td><img src="./resources/Steel.png" width="20">Steel: {format_number(resources["Base_Steel"])}</td>',
            ),
            (
                f'<td>Air/Naval Bases: {format_number(buildings.get("air_base", 0))} / {format_number(buildings.get("naval_base", 0))}</td>',
                f'<td>State ID: {state_id}</td>',
                f'<td><img src="./resources/Chromium.png" width="20">Chromium: {format_number(resources["Base_Chrome"])}</td>',
            ),
        ]
        label = html.escape(name.replace("_", " ") + (f" ({country})" if country else ""))
        tooltip = '<table><tr><td colspan="3" style="text-align: center;">' + label + "</td></tr>"
        tooltip += "".join("<tr>" + "".join(row) + "</tr>" for row in tooltip_rows) + "</table>"

        data[name] = {
            "State_ID": state_id,
            "Owner_Tag": owner_tag,
            "State_Status": status,
            "Country": country,
            "Manpower": manpower,
            "VP": vp,
            "States": 1,
            "Provinces": province_count,
            "Infra": buildings.get("infrastructure", 0),
            "State_Category": category_values[0] if category_values else "unknown",
            "MIC": buildings.get("arms_factory", 0),
            "NIC": buildings.get("dockyard", 0),
            "CIC": buildings.get("industrial_complex", 0),
            "Total_Factories": total_factories,
            **resources,
            "Total_Base_Resources": sum(resources.values()),
            "Air_Base": buildings.get("air_base", 0),
            "Naval_Base": buildings.get("naval_base", 0),
            "Core_Tags": cores,
            "value": values,
            "tooltip": {"content": tooltip},
        }
    if len(data) != len(names):
        missing = sorted(set(names.values()) - set(data))
        raise RuntimeError(f"Read {len(data)} state records; missing: {missing[:20]}")
    return data


def main() -> None:
    game = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_GAME
    names = map_update.load_state_names(game)
    data = state_data(game, names)
    RESOURCE_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Updated {len(data)} state records from {game}")


if __name__ == "__main__":
    main()
