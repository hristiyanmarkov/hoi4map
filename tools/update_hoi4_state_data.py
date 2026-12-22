"""Refresh state details and country summaries from HOI4's installed game data.

Usage:
    python tools/update_hoi4_state_data.py "F:/SteamLibrary/steamapps/common/Hearts of Iron IV"

The game's state history is the source of truth for manpower, ownership,
resources, buildings, victory points, categories, and provinces. Country
colors, flags, and base icons come from the game definitions. Conditional DLC
branches are not simulated.
"""

from __future__ import annotations

import csv
import html
import json
import hashlib
import re
import struct
import sys
import zlib
from collections import defaultdict
from pathlib import Path

import update_hoi4_map as map_update


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_GAME = map_update.DEFAULT_GAME
RESOURCE_FILE = ROOT / "resources/resources.json"
FLAG_DIR = ROOT / "resources/flags"
COUNTRY_FILE = ROOT / "resources/countries.json"
DETAIL_ICON_DIR = ROOT / "resources"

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
    "bunker",
    "coastal_bunker",
    "anti_air_building",
    "radar_station",
    "rocket_site",
    "synthetic_refinery",
    "nuclear_reactor",
    "fuel_silo",
}


def province_attributes(game: Path) -> dict[int, tuple[str, bool, str]]:
    result: dict[int, tuple[str, bool, str]] = {}
    definition_file = game / "map/definition.csv"
    with definition_file.open(encoding="utf-8-sig", newline="") as source:
        for row in csv.reader(source, delimiter=";"):
            if len(row) < 7:
                continue
            try:
                province_id = int(row[0])
            except ValueError:
                continue
            result[province_id] = (row[4].strip().lower(), row[5].strip().lower() == "true", row[6].strip().lower())
    if not result:
        raise RuntimeError(f"No province definitions found in {definition_file}")
    return result


def png_chunk(kind: bytes, payload: bytes) -> bytes:
    body = kind + payload
    return struct.pack(">I", len(payload)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)


def tga_to_png(source: Path, destination: Path) -> None:
    data = source.read_bytes()
    if len(data) < 18 or data[2] != 2 or data[1] != 0:
        raise ValueError(f"Unsupported TGA format in {source}")
    width, height, bits_per_pixel, descriptor = struct.unpack_from("<HHBB", data, 12)
    if bits_per_pixel not in (24, 32):
        raise ValueError(f"Unsupported TGA pixel depth in {source}: {bits_per_pixel}")

    bytes_per_pixel = bits_per_pixel // 8
    offset = 18 + data[0]
    expected_size = width * height * bytes_per_pixel
    pixels = data[offset:offset + expected_size]
    if len(pixels) != expected_size:
        raise ValueError(f"Truncated TGA image: {source}")

    rows = bytearray()
    for y in range(height):
        source_y = y if descriptor & 0x20 else height - 1 - y
        rows.append(0)
        for x in range(width):
            source_x = width - 1 - x if descriptor & 0x10 else x
            start = (source_y * width + source_x) * bytes_per_pixel
            blue, green, red = pixels[start:start + 3]
            alpha = pixels[start + 3] if bytes_per_pixel == 4 and descriptor & 0x0F else 255
            rows.extend((red, green, blue, alpha))

    png = (
        b"\x89PNG\r\n\x1a\n"
        + png_chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
        + png_chunk(b"IDAT", zlib.compress(bytes(rows), 9))
        + png_chunk(b"IEND", b"")
    )
    destination.write_bytes(png)


def dds_to_png(source: Path, destination: Path, crop: tuple[int, int, int, int] | None = None) -> None:
    data = source.read_bytes()
    if data[:4] != b"DDS " or len(data) < 128:
        raise ValueError(f"Unsupported DDS file: {source}")
    height, width = struct.unpack_from("<II", data, 12)
    bits_per_pixel = struct.unpack_from("<I", data, 88)[0]
    masks = struct.unpack_from("<IIII", data, 92)
    if bits_per_pixel != 32 or data[84:88] != b"\0\0\0\0":
        raise ValueError(f"Expected an uncompressed 32-bit DDS image: {source}")
    if width * height * 4 > len(data) - 128:
        raise ValueError(f"Truncated DDS image: {source}")

    def channel(pixel: int, mask: int) -> int:
        shift = (mask & -mask).bit_length() - 1
        maximum = mask >> shift
        return ((pixel & mask) >> shift) * 255 // maximum if maximum else 0

    if crop is None:
        left, top, out_width, out_height = 0, 0, width, height
    else:
        left, top, out_width, out_height = crop
        if left < 0 or top < 0 or left + out_width > width or top + out_height > height:
            raise ValueError(f"Crop is outside DDS image: {source}")
    rows = bytearray()
    for y in range(top, top + out_height):
        rows.append(0)
        for x in range(left, left + out_width):
            offset = 128 + (y * width + x) * 4
            pixel = int.from_bytes(data[offset:offset + 4], "little")
            rows.extend(channel(pixel, mask) for mask in masks)
    png = (
        b"\x89PNG\r\n\x1a\n"
        + png_chunk(b"IHDR", struct.pack(">IIBBBBB", out_width, out_height, 8, 6, 0, 0, 0))
        + png_chunk(b"IDAT", zlib.compress(bytes(rows), 9))
        + png_chunk(b"IEND", b"")
    )
    destination.write_bytes(png)


def country_flag_source(game: Path, owner_tag: str) -> Path | None:
    flags_dirs = [game / "gfx/flags/medium", game / "gfx/flags/small"]
    history_dir = game / "history/countries"
    files = list(history_dir.glob(f"{owner_tag} - *.txt"))
    cosmetic_tag = None
    ideology = None
    if files:
        text = files[0].read_text(encoding="utf-8-sig", errors="replace")
        cosmetic_match = re.search(
            r"(?m)^\s*set_cosmetic_tag\s*=\s*\"?([A-Za-z0-9_]+)", text
        )
        politics_match = re.search(r"(?s)set_politics\s*=\s*\{(.*?)\}", text)
        if cosmetic_match:
            cosmetic_tag = cosmetic_match.group(1)
        if politics_match:
            ideology_match = re.search(r"\bruling_party\s*=\s*([A-Za-z0-9_]+)", politics_match.group(1))
            if ideology_match:
                ideology = ideology_match.group(1)

    candidates = []
    filenames = []
    if cosmetic_tag and ideology:
        filenames.append(f"{cosmetic_tag}_{ideology}.tga")
    if ideology:
        filenames.append(f"{owner_tag}_{ideology}.tga")
    if cosmetic_tag:
        filenames.append(f"{cosmetic_tag}.tga")
    filenames.append(f"{owner_tag}.tga")
    for flags_dir in flags_dirs:
        candidates.extend(flags_dir / filename for filename in filenames)
    return next((candidate for candidate in candidates if candidate.is_file()), None)


def export_country_flags(game: Path, data: dict[str, dict]) -> int:
    FLAG_DIR.mkdir(parents=True, exist_ok=True)
    owner_tags = sorted({row["Owner_Tag"] for row in data.values() if row.get("Owner_Tag")})
    missing = []
    for owner_tag in owner_tags:
        source = country_flag_source(game, owner_tag)
        if source is None:
            missing.append(owner_tag)
            continue
        tga_to_png(source, FLAG_DIR / f"{owner_tag}.png")
    if missing:
        raise RuntimeError(f"Missing source flags for owner tags: {', '.join(missing)}")
    return len(owner_tags)


def export_base_icons(game: Path) -> int:
    map_icons = game / "gfx/interface/mapicons"
    sources = {
        "Air_Base.png": ("mapicon_building_airbase.dds", (0, 0, 30, 30)),
        "Naval_Base.png": ("mapicon_building_navalbase.dds", (0, 0, 30, 29)),
    }
    for filename, (source_name, crop) in sources.items():
        source = map_icons / source_name
        if not source.is_file():
            raise RuntimeError(f"Missing game icon: {source}")
        dds_to_png(source, DETAIL_ICON_DIR / filename, crop)
    return len(sources)


def country_colors(game: Path) -> dict[str, str]:
    tag_paths: dict[str, Path] = {}
    for tag_file in sorted((game / "common/country_tags").glob("*.txt")):
        text = tag_file.read_text(encoding="utf-8-sig", errors="replace")
        for tag, relative_path in re.findall(
            r'(?m)^\s*([A-Z0-9_]+)\s*=\s*"(countries/[^"\r\n]+)"', text
        ):
            tag_paths[tag] = game / "common" / relative_path

    result = {}
    for tag, path in tag_paths.items():
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8-sig", errors="replace")
        match = re.search(r"\bcolor\s*=\s*\{\s*(\d+)\s+(\d+)\s+(\d+)", text)
        if match:
            result[tag] = "#" + "".join(f"{min(255, int(value)):02x}" for value in match.groups())
    return result


def country_factions(game: Path) -> dict[str, str]:
    template_names: dict[str, str] = {}
    for path in (game / "common/factions/templates").rglob("*.txt"):
        text = path.read_text(encoding="utf-8-sig", errors="replace")
        for match in re.finditer(r"(?m)^\s*(faction_template_[A-Za-z0-9_]+)\s*=\s*\{", text):
            header = text[match.end():].split("goals =", 1)[0]
            name = re.search(r"(?m)^\s*name\s*=\s*([A-Za-z0-9_]+)", header)
            if name:
                template_names[match.group(1)] = name.group(1).replace("_", " ")

    faction_by_tag: dict[str, str] = {}
    for path in (game / "history/countries").glob("*.txt"):
        tag = path.name[:3]
        try:
            root = assignments(path.read_text(encoding="utf-8-sig", errors="replace"))
        except ValueError:
            continue
        templates = values_for(root, "create_faction_from_template")
        if not templates or not templates[0]:
            continue
        faction_name = template_names.get(str(templates[0]), str(templates[0]).removeprefix("faction_template_").replace("_", " ").title())
        members = values_for(root, "add_to_faction")
        for member in members:
            if member:
                faction_by_tag[str(member)] = faction_name
        if not members:
            faction_by_tag[tag] = faction_name
    return faction_by_tag


def country_data(game: Path, state_rows: dict[str, dict]) -> dict[str, dict]:
    color_by_tag = country_colors(game)
    faction_by_tag = country_factions(game)
    faction_colors = {
        "Allies": "#4d8cbb",
        "Axis": "#b9554c",
        "Comintern": "#c98d42",
        "No faction": "#647175",
    }
    totals: dict[str, dict] = defaultdict(lambda: defaultdict(int))
    names: dict[str, str] = {}
    localisations = {}
    for path in (game / "localisation/english").glob("*countries*_l_english.yml"):
        text = path.read_text(encoding="utf-8-sig", errors="replace")
        localisations.update({
            key: value
            for key, value in re.findall(r'(?m)^\s*([A-Za-z0-9_]+):\s*"([^"]+)"', text)
        })

    for history_file in (game / "history/countries").glob("*.txt"):
        tag = history_file.name[:3]
        if not re.fullmatch(r"[A-Z0-9]{3}", tag):
            continue
        text = history_file.read_text(encoding="utf-8-sig", errors="replace")
        politics = re.search(r"(?s)set_politics\s*=\s*\{(.*?)\}", text)
        ideology_match = re.search(r"\bruling_party\s*=\s*([A-Za-z0-9_]+)", politics.group(1)) if politics else None
        cosmetic = re.search(r"(?m)^\s*set_cosmetic_tag\s*=\s*([A-Z0-9_]+)", text)
        ideology = ideology_match.group(1) if ideology_match else None
        cosmetic_tag = cosmetic.group(1) if cosmetic else None
        for key in (
            f"{cosmetic_tag}_{ideology}" if cosmetic_tag and ideology else None,
            f"{tag}_{ideology}" if ideology else None,
        ):
            if key and key in localisations:
                names[tag] = localisations[key]
                break

    for row in state_rows.values():
        tag = row.get("Owner_Tag")
        if not tag:
            continue
        names.setdefault(tag, row.get("Country") or tag)
        country = totals[tag]
        country["States"] += 1
        for field in (
            "Provinces", "Manpower", "VP", "Infra", "MIC", "NIC", "CIC",
            "Total_Factories", "Base_Oil", "Base_Alum", "Base_Rubber",
            "Base_Tungsten", "Base_Steel", "Base_Chrome", "Total_Base_Resources",
            "Air_Base", "Naval_Base",
        ):
            country[field] += int(row.get(field) or 0)

    result = {}
    for tag, values in totals.items():
        if tag in color_by_tag:
            color = color_by_tag[tag]
        else:
            digest = hashlib.sha256(tag.encode("ascii", errors="ignore")).digest()
            color = "#" + "".join(f"{64 + byte % 128:02x}" for byte in digest[:3])
        values["Color"] = color
        values["Tag"] = tag
        values["Country"] = names[tag]
        faction = faction_by_tag.get(tag, "No faction")
        values["Faction"] = faction
        values["Faction_Color"] = faction_colors.get(faction, "#" + "".join(
            f"{64 + byte % 128:02x}" for byte in hashlib.sha256(faction.encode("utf-8")).digest()[:3]
        ))
        values["Flag"] = f"./resources/flags/{tag}.png"
        values["value"] = [
            values["Manpower"], values["Total_Factories"], values["Base_Oil"],
            values["Base_Alum"], values["Base_Rubber"], values["Base_Tungsten"],
            values["Base_Steel"], values["Base_Chrome"],
        ]
        result[tag] = dict(values)
    return dict(sorted(result.items(), key=lambda item: item[1]["Country"].casefold()))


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
    province_data = province_attributes(game)
    state_provinces = map_update.load_state_provinces(game)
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
        terrain_counts: defaultdict[str, int] = defaultdict(int)
        coastal = False
        for province_id in state_provinces.get(state_id, []):
            province_type, province_coastal, terrain_name = province_data.get(province_id, ("", False, "unknown"))
            if province_type == "land":
                terrain_counts[terrain_name] += 1
                coastal = coastal or province_coastal
        terrain = min(terrain_counts, key=lambda item: (-terrain_counts[item], item)) if terrain_counts else "unknown"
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
                f'<td><img src="./resources/VP.png" width="20">VP: {vp}</td>',
                f'<td>Category: {html.escape(str(category_values[0] if category_values else "unknown"))}</td>',
            ),
            (
                f'<td><img src="./resources/Infrastructure.png" width="20">Infrastructure: {format_number(buildings.get("infrastructure", 0))}</td>',
                f'<td><img src="./resources/Civilian_factory.png" width="20">Civ. Factories: {format_number(buildings.get("industrial_complex", 0))}</td>',
                f'<td><img src="./resources/Military_factory.png" width="20">Mil. Factories: {format_number(buildings.get("arms_factory", 0))}</td>',
            ),
            (
                f'<td><img src="./resources/Air_Base.png" width="20">Air Base: {format_number(buildings.get("air_base", 0))}</td>',
                f'<td><img src="./resources/Naval_Base.png" width="20">Naval Bases: {format_number(buildings.get("naval_base", 0))}</td>',
                f'<td><img src="./resources/Naval_dockyard.png" width="20">Naval Dockyards: {format_number(buildings.get("dockyard", 0))}</td>',
            ),
            (
                f'<td><img src="./resources/Oil.png" width="20">Oil: {format_number(resources["Base_Oil"])}</td>',
                f'<td><img src="./resources/Aluminum.png" width="20">Aluminum: {format_number(resources["Base_Alum"])}</td>',
                f'<td><img src="./resources/Rubber.png" width="20">Rubber: {format_number(resources["Base_Rubber"])}</td>',
            ),
            (
                f'<td><img src="./resources/Tungsten.png" width="20">Tungsten: {format_number(resources["Base_Tungsten"])}</td>',
                f'<td><img src="./resources/Steel.png" width="20">Steel: {format_number(resources["Base_Steel"])}</td>',
                f'<td><img src="./resources/Chromium.png" width="20">Chromium: {format_number(resources["Base_Chrome"])}</td>',
            ),
            (
                f'<td>State Status: {html.escape(status)}</td>',
                f'<td>Provinces: {province_count}</td>',
                f'<td>State ID: {state_id}</td>',
            ),
            (
                f'<td>Terrain: {html.escape(terrain.title())}</td>',
                f'<td>Coastal: {"Yes" if coastal else "No"}</td>',
                f'<td>Forts (land/coast): {format_number(buildings.get("bunker", 0))} / {format_number(buildings.get("coastal_bunker", 0))}</td>',
            ),
            (
                f'<td>Anti-Air: {format_number(buildings.get("anti_air_building", 0))}</td>',
                f'<td>Radar: {format_number(buildings.get("radar_station", 0))}</td>',
                f'<td>Synthetic Refineries: {format_number(buildings.get("synthetic_refinery", 0))}</td>',
            ),
            (
                f'<td>Fuel Silos: {format_number(buildings.get("fuel_silo", 0))}</td>',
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
            "Terrain": terrain,
            "Coastal": coastal,
            "MIC": buildings.get("arms_factory", 0),
            "NIC": buildings.get("dockyard", 0),
            "CIC": buildings.get("industrial_complex", 0),
            "Total_Factories": total_factories,
            **resources,
            "Total_Base_Resources": sum(resources.values()),
            "Air_Base": buildings.get("air_base", 0),
            "Naval_Base": buildings.get("naval_base", 0),
            "Land_Forts": buildings.get("bunker", 0),
            "Coastal_Forts": buildings.get("coastal_bunker", 0),
            "Anti_Air": buildings.get("anti_air_building", 0),
            "Radar": buildings.get("radar_station", 0),
            "Rocket_Site": buildings.get("rocket_site", 0),
            "Synthetic_Refinery": buildings.get("synthetic_refinery", 0),
            "Nuclear_Reactor": buildings.get("nuclear_reactor", 0),
            "Fuel_Silo": buildings.get("fuel_silo", 0),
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
    flags_written = export_country_flags(game, data)
    icons_written = export_base_icons(game)
    countries = country_data(game, data)
    COUNTRY_FILE.write_text(json.dumps(countries, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Updated {len(data)} state records from {game}")
    print(f"Exported {flags_written} owner flags to {FLAG_DIR}")
    print(f"Exported {icons_written} base icons to {DETAIL_ICON_DIR}")
    print(f"Wrote {len(countries)} country summaries to {COUNTRY_FILE}")


if __name__ == "__main__":
    main()
