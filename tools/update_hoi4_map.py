"""Rebuild the Mapael state geometry and area names from an installed HOI4 copy.

Usage:
    python tools/update_hoi4_map.py "F:/SteamLibrary/steamapps/common/Hearts of Iron IV"

Requires NumPy. The script reads vanilla game files and writes only this repo's
map geometry and active state data. The game installation itself is untouched.
"""

from __future__ import annotations

import csv
import html
import json
import re
import struct
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_GAME = Path(r"F:\SteamLibrary\steamapps\common\Hearts of Iron IV")
MAP_FILE = ROOT / "mapsvg/js/maps/hoi4map.js"
BUTTONS_FILE = ROOT / "mapsvg/js/hoi4_buttons.js"
RESOURCE_FILE = ROOT / "resources/resources.json"


def load_state_names(game: Path) -> dict[int, str]:
    localisation = game / "localisation/english/state_names_l_english.yml"
    text = localisation.read_text(encoding="utf-8-sig", errors="replace")
    names = {
        int(state_id): name.strip().replace(" ", "_")
        for state_id, name in re.findall(
            r'(?m)^\s*STATE_(\d+):\s*"([^"]+)"', text
        )
    }
    if not names:
        raise RuntimeError(f"No state names found in {localisation}")

    # HOI4 deliberately reuses a few localization labels (for example, the
    # Amazon impassable areas). Preserve the repo's established state names for
    # those IDs so all interactive area IDs stay unique.
    resources = json.loads(RESOURCE_FILE.read_text(encoding="utf-8-sig"))
    legacy_by_id = {
        int(options["State_ID"]): name
        for name, options in resources.items()
        if isinstance(options, dict) and isinstance(options.get("State_ID"), int)
    }
    grouped: dict[str, list[int]] = defaultdict(list)
    for state_id, name in names.items():
        grouped[name].append(state_id)
    used: set[str] = set()
    for base_name, state_ids in grouped.items():
        if len(state_ids) == 1:
            used.add(base_name)
            continue
        for index, state_id in enumerate(sorted(state_ids), 1):
            candidate = legacy_by_id.get(state_id, base_name)
            if candidate in used or (candidate == base_name and index > 1):
                candidate = f"{base_name}_{index}"
            names[state_id] = candidate
            used.add(candidate)
    return names


def load_state_provinces(game: Path) -> dict[int, list[int]]:
    state_dir = game / "history/states"
    result: dict[int, list[int]] = {}
    for path in state_dir.glob("*.txt"):
        text = path.read_text(encoding="utf-8-sig", errors="replace")
        state_match = re.search(r"(?m)^\s*id\s*=\s*(\d+)", text)
        provinces_match = re.search(
            r"(?s)\bprovinces\s*=\s*\{([^}]*)\}", text
        )
        if not state_match or not provinces_match:
            continue
        state_id = int(state_match.group(1))
        result[state_id] = [
            int(value)
            for value in re.findall(r"\d+", provinces_match.group(1))
        ]
    if not result:
        raise RuntimeError(f"No state province lists found under {state_dir}")
    return result


def load_state_raster(game: Path, state_provinces: dict[int, list[int]]) -> tuple[np.ndarray, int, int]:
    definition_file = game / "map/definition.csv"
    definitions: list[tuple[int, int]] = []
    max_province = 0
    with definition_file.open(encoding="utf-8-sig", newline="") as source:
        for row in csv.reader(source, delimiter=";"):
            if len(row) < 4:
                continue
            province_id, red, green, blue = map(int, row[:4])
            encoded_color = red | (green << 8) | (blue << 16)
            definitions.append((encoded_color, province_id))
            max_province = max(max_province, province_id)

    province_states = np.zeros(max_province + 1, dtype=np.uint16)
    for state_id, province_ids in state_provinces.items():
        for province_id in province_ids:
            if province_id >= len(province_states):
                raise RuntimeError(f"Province {province_id} is missing from definition.csv")
            province_states[province_id] = state_id

    bitmap = (game / "map/provinces.bmp").read_bytes()
    if bitmap[:2] != b"BM":
        raise RuntimeError("The game provinces.bmp is not a BMP file")
    pixel_offset = struct.unpack_from("<I", bitmap, 10)[0]
    width, signed_height = struct.unpack_from("<ii", bitmap, 18)
    bits_per_pixel = struct.unpack_from("<H", bitmap, 28)[0]
    if bits_per_pixel != 24:
        raise RuntimeError(f"Expected a 24-bit provinces.bmp, got {bits_per_pixel}-bit")

    height = abs(signed_height)
    stride = ((width * 3 + 3) // 4) * 4
    pixels = np.frombuffer(bitmap, dtype=np.uint8, offset=pixel_offset)
    pixels = pixels[: stride * height].reshape(height, stride)[:, : width * 3]
    pixels = pixels.reshape(height, width, 3)
    if signed_height > 0:
        pixels = pixels[::-1]

    # BMP stores BGR bytes; definition.csv stores RGB values.
    colors = (
        pixels[:, :, 2].astype(np.uint32)
        | (pixels[:, :, 1].astype(np.uint32) << 8)
        | (pixels[:, :, 0].astype(np.uint32) << 16)
    )
    color_keys = np.array([item[0] for item in definitions], dtype=np.uint32)
    province_values = np.array([item[1] for item in definitions], dtype=np.uint16)
    order = np.argsort(color_keys)
    color_keys = color_keys[order]
    province_values = province_values[order]

    positions = np.searchsorted(color_keys, colors)
    clipped = np.minimum(positions, len(color_keys) - 1)
    matched = (positions < len(color_keys)) & (color_keys[clipped] == colors)
    province_ids = np.zeros(colors.shape, dtype=np.uint16)
    province_ids[matched] = province_values[positions[matched]]
    states = province_states[province_ids]
    return states, width, height


def add_boundary_edges(
    edges_by_state: list[list[tuple[int, int]]],
    state_ids: np.ndarray,
    starts: np.ndarray,
    ends: np.ndarray,
) -> None:
    for state_id, start, end in zip(state_ids, starts, ends):
        if state_id:
            edges_by_state[int(state_id)].append((int(start), int(end)))


def simplify_collinear(points: list[int], stride: int) -> list[int]:
    if len(points) < 4:
        return points
    compact = [points[0]]
    previous_direction: tuple[int, int] | None = None
    for vertex in points[1:]:
        previous = compact[-1]
        dx = (vertex % stride) - (previous % stride)
        dy = (vertex // stride) - (previous // stride)
        direction = (0 if dx == 0 else (1 if dx > 0 else -1),
                     0 if dy == 0 else (1 if dy > 0 else -1))
        if direction == previous_direction and len(compact) > 1:
            compact[-1] = vertex
        else:
            compact.append(vertex)
            previous_direction = direction
    if compact[-1] == compact[0]:
        compact.pop()
    if len(compact) > 2:
        first = compact[0]
        before = compact[-1]
        after = compact[1]
        d1 = ((first % stride) - (before % stride),
              (first // stride) - (before // stride))
        d2 = ((after % stride) - (first % stride),
              (after // stride) - (first // stride))
        if d1 == d2:
            compact.pop(0)
    return compact


def rdp(points: list[tuple[int, int]], tolerance: float) -> list[tuple[int, int]]:
    if len(points) <= 3:
        return points
    keep = bytearray(len(points))
    keep[0] = keep[-1] = 1
    stack = [(0, len(points) - 1)]
    tolerance_sq = tolerance * tolerance
    while stack:
        start, end = stack.pop()
        x1, y1 = points[start]
        x2, y2 = points[end]
        dx, dy = x2 - x1, y2 - y1
        length_sq = dx * dx + dy * dy
        best_index = -1
        best_distance = tolerance_sq
        for index in range(start + 1, end):
            x, y = points[index]
            if length_sq:
                cross = (x - x1) * dy - (y - y1) * dx
                distance_sq = (cross * cross) / length_sq
            else:
                distance_sq = (x - x1) ** 2 + (y - y1) ** 2
            if distance_sq > best_distance:
                best_index, best_distance = index, distance_sq
        if best_index >= 0:
            keep[best_index] = 1
            stack.append((start, best_index))
            stack.append((best_index, end))
    return [point for index, point in enumerate(points) if keep[index]]


def trace_state(state_edges: list[tuple[int, int]], width: int, state_id: int) -> list[list[tuple[int, int]]]:
    if not state_edges:
        return []
    stride = width + 1
    outgoing: dict[int, list[int]] = defaultdict(list)
    for edge_index, (start, _) in enumerate(state_edges):
        outgoing[start].append(edge_index)

    used = bytearray(len(state_edges))
    rings: list[list[tuple[int, int]]] = []
    for first_edge in range(len(state_edges)):
        if used[first_edge]:
            continue
        start_vertex = state_edges[first_edge][0]
        vertices = [start_vertex]
        edge_index = first_edge
        previous_direction = 0
        first_direction = True

        while not used[edge_index]:
            used[edge_index] = 1
            start, end = state_edges[edge_index]
            x1, y1 = start % stride, start // stride
            x2, y2 = end % stride, end // stride
            direction = {(1, 0): 0, (0, 1): 1, (-1, 0): 2, (0, -1): 3}[(x2 - x1, y2 - y1)]
            if first_direction:
                previous_direction = direction
                first_direction = False
            vertices.append(end)
            if end == start_vertex:
                break

            candidates = [candidate for candidate in outgoing.get(end, ()) if not used[candidate]]
            if not candidates:
                break
            # Keep the state on the same side of each directed edge and split
            # diagonal pixel contacts into separate, well-formed contours.
            def turn_rank(candidate: int) -> tuple[int, int]:
                _, candidate_end = state_edges[candidate]
                cx, cy = candidate_end % stride, candidate_end // stride
                turn = ((0 if cx > x2 else 2 if cx < x2 else 1 if cy > y2 else 3)
                        - direction) % 4
                return ({1: 0, 0: 1, 3: 2, 2: 3}[turn], candidate)

            edge_index = min(candidates, key=turn_rank)

        if vertices[-1] != vertices[0]:
            raise RuntimeError(f"Could not close a state {state_id} border contour")
        if len(vertices) >= 5:
            vertices = simplify_collinear(vertices, stride)
            points = [(vertex % stride, vertex // stride) for vertex in vertices]
            # Run simplification on a split closed ring and rejoin it.
            if len(points) > 4:
                anchor = max(range(1, len(points)), key=lambda i: (points[i][0] - points[0][0]) ** 2 + (points[i][1] - points[0][1]) ** 2)
                first_half = rdp(points[: anchor + 1], 1.2)
                second_half = rdp(points[anchor:] + [points[0]], 1.2)
                points = first_half[:-1] + second_half[:-1]
            if len(points) >= 3:
                rings.append(points)
    return rings


def build_paths(states: np.ndarray, width: int, height: int, names: dict[int, str]) -> dict[str, str]:
    edges_by_state: list[list[tuple[int, int]]] = [
        [] for _ in range(max(names) + 1)
    ]
    stride = width + 1

    # Adjacent columns: right edge for the left state and reversed left edge
    # for the right state.
    left = states[:, :-1]
    right = states[:, 1:]
    ys, xs = np.where(left != right)
    x_edge = xs + 1
    vertex_top = ys * stride + x_edge
    vertex_bottom = vertex_top + stride
    add_boundary_edges(edges_by_state, left[ys, xs], vertex_top, vertex_bottom)
    add_boundary_edges(edges_by_state, right[ys, xs], vertex_bottom, vertex_top)

    # Adjacent rows: bottom edge for the top state and reversed top edge for
    # the bottom state.
    top = states[:-1, :]
    bottom = states[1:, :]
    ys, xs = np.where(top != bottom)
    y_edge = ys + 1
    vertex_left = y_edge * stride + xs
    vertex_right = vertex_left + 1
    add_boundary_edges(edges_by_state, top[ys, xs], vertex_right, vertex_left)
    add_boundary_edges(edges_by_state, bottom[ys, xs], vertex_left, vertex_right)

    # Close state boundaries at the bitmap's outside edges.
    x = np.arange(width, dtype=np.int64)
    add_boundary_edges(edges_by_state, states[0, :], x, x + 1)
    bottom_left = height * stride
    add_boundary_edges(edges_by_state, states[-1, :], bottom_left + x + 1, bottom_left + x)
    y = np.arange(height, dtype=np.int64)
    left_top = y * stride
    add_boundary_edges(edges_by_state, states[:, 0], left_top + stride, left_top)
    right_top = y * stride + width
    add_boundary_edges(edges_by_state, states[:, -1], right_top, right_top + stride)

    paths: dict[str, str] = {}
    for state_id, name in names.items():
        rings = trace_state(edges_by_state[state_id], width, state_id)
        commands = []
        for ring in rings:
            commands.append("M" + "L".join(f"{x} {y}" for x, y in ring) + "Z")
        if commands:
            paths[name] = "".join(commands)
    return paths


def json_area_block(text: str) -> tuple[int, int, dict[str, dict]]:
    start_key = text.find("areas:")
    if start_key < 0:
        raise RuntimeError("Could not find active map area data in hoi4_buttons.js")
    start = text.find("{", start_key)
    if start < 0:
        raise RuntimeError("Could not find the opening area object")

    depth = 0
    in_string = False
    escaped = False
    end = -1
    for index in range(start, len(text)):
        char = text[index]
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                end = index + 1
                break
    if end < 0:
        raise RuntimeError("Could not find the end of the active area object")
    areas = json.loads(text[start:end])
    return start, end, areas


def top_level_json_entries(text: str, start: int, end: int) -> list[tuple[str, int, int, int, int, dict]]:
    decoder = json.JSONDecoder()
    entries = []
    cursor = start + 1
    while cursor < end - 1:
        while cursor < end - 1 and text[cursor] in " \t\r\n,":
            cursor += 1
        if cursor >= end - 1:
            break
        key_start = cursor
        key, key_end = decoder.raw_decode(text, cursor)
        if not isinstance(key, str):
            raise RuntimeError("An active map area key is not a string")
        cursor = key_end
        while cursor < end and text[cursor].isspace():
            cursor += 1
        if text[cursor] != ":":
            raise RuntimeError(f"Missing colon after map area {key!r}")
        cursor += 1
        while cursor < end and text[cursor].isspace():
            cursor += 1
        value_start = cursor
        value, value_end = decoder.raw_decode(text, cursor)
        if not isinstance(value, dict):
            raise RuntimeError(f"Map area {key!r} is not an object")
        entries.append((key, key_start, key_end, value_start, value_end, value))
        cursor = value_end
    return entries


def update_project(game: Path, paths: dict[str, str], names: dict[int, str]) -> None:
    resources = json.loads(RESOURCE_FILE.read_text(encoding="utf-8-sig"))
    current_by_id = {state_id: name for state_id, name in names.items()}
    normalized_resources: dict[str, dict] = {}
    for old_name, options in resources.items():
        state_id = options.get("State_ID")
        if state_id not in current_by_id:
            raise RuntimeError(f"Resource entry {old_name!r} has no current game state ID")
        new_name = current_by_id[state_id]
        if new_name in normalized_resources:
            raise RuntimeError(f"Duplicate current state name {new_name!r}")
        normalized_resources[new_name] = options

    buttons_text = BUTTONS_FILE.read_text(encoding="utf-8-sig")
    area_start, area_end, areas = json_area_block(buttons_text)
    areas_by_id: dict[int, dict] = {}
    for old_name, options in areas.items():
        state_id = options.get("State_ID")
        if state_id is None or state_id in areas_by_id:
            raise RuntimeError(f"Invalid or duplicate active area ID for {old_name!r}")
        areas_by_id[state_id] = options

    updated_areas: dict[str, dict] = {}
    for state_id, name in names.items():
        if name in updated_areas:
            raise RuntimeError(f"Duplicate current map area name {name!r}")
        options = areas_by_id.get(state_id)
        if options is None:
            options = {
                "State_ID": state_id,
                "value": ["unknown", "unknown", "unknown", "unknown", "unknown", "unknown"],
                "dataMissing": True,
                "tooltip": {
                    "content": (
                        f'<table><tr><td colspan="3" style="text-align:center;">{html.escape(name.replace("_", " "))}</td></tr>'
                        '<tr><td colspan="3">State details are unavailable in the 1.14.5 source workbook.</td></tr></table>'
                    )
                },
            }
        else:
            options = dict(options)
            tooltip = options.get("tooltip", {}).get("content", "")
            old_display = next(
                (key.replace("_", " ") for key, candidate in areas.items() if candidate.get("State_ID") == state_id),
                name.replace("_", " "),
            )
            new_display = html.escape(name.replace("_", " "))
            tooltip = tooltip.replace(old_display, new_display)
            options["tooltip"] = {**options.get("tooltip", {}), "content": tooltip}
        updated_areas[name] = options

    # Keep existing area object formatting intact. This makes map updates easy
    # to review despite the large tooltip data stored in the active config.
    original_entries = top_level_json_entries(buttons_text, area_start, area_end)
    replacements: list[tuple[int, int, str]] = []
    existing_ids: set[int] = set()
    for old_name, key_start, key_end, value_start, value_end, old_options in original_entries:
        state_id = old_options.get("State_ID")
        if not isinstance(state_id, int):
            after_value = value_end
            while after_value < area_end and buttons_text[after_value].isspace():
                after_value += 1
            if after_value < area_end and buttons_text[after_value] == ",":
                replacements.append((key_start, after_value + 1, ""))
            else:
                before_key = key_start - 1
                while before_key > area_start and buttons_text[before_key].isspace():
                    before_key -= 1
                if buttons_text[before_key] == ",":
                    replacements.append((before_key, value_end, ""))
            continue
        existing_ids.add(state_id)
        new_name = current_by_id[state_id]
        if old_name == new_name:
            continue
        raw_entry = buttons_text[key_start:value_end]
        key_token_end = key_end - key_start
        raw_entry = json.dumps(new_name, ensure_ascii=False) + raw_entry[key_token_end:]
        country = old_options.get("Country", "")
        title = new_name + (f" ({country})" if country else "")
        tooltip_pattern = re.compile(r'("tooltip"\s*:\s*\{\s*"content"\s*:\s*)("(?:\\.|[^"\\])*")')
        tooltip_match = tooltip_pattern.search(raw_entry)
        if tooltip_match:
            content = json.loads(tooltip_match.group(2))
            content = re.sub(
                r'(<td colspan="3"[^>]*>).*?(</td>)',
                lambda match: match.group(1) + title + match.group(2),
                content,
                count=1,
            )
            raw_entry = (
                raw_entry[:tooltip_match.start(2)]
                + json.dumps(content, ensure_ascii=False)
                + raw_entry[tooltip_match.end(2):]
            )
        replacements.append((key_start, value_end, raw_entry))

    block = buttons_text[area_start:area_end]
    for replace_start, replace_end, replacement in reversed(replacements):
        block = block[:replace_start - area_start] + replacement + block[replace_end - area_start:]
    missing_blocks = []
    for state_id, name in names.items():
        if state_id in existing_ids:
            continue
        options = updated_areas[name]
        area_text = json.dumps(options, ensure_ascii=False, indent=2)
        area_text = "\n".join("        " + line for line in area_text.splitlines())
        missing_blocks.append("        " + json.dumps(name, ensure_ascii=False) + ": " + area_text.strip())
    if missing_blocks:
        body = block[:-1].rstrip()
        if body.endswith(","):
            body = body[:-1].rstrip()
        block = body + ",\n" + ",\n".join(missing_blocks) + "\n    }"
    buttons_text = buttons_text[:area_start] + block + buttons_text[area_end:]

    map_text = MAP_FILE.read_text(encoding="utf-8-sig")
    map_text = re.sub(r"width\s*:\s*[\d.]+,\s*height\s*:\s*[\d.]+", "width : 5632,\n                    height : 2048", map_text, count=1)
    elems_start = map_text.index("'elems': {") + len("'elems': {")
    elems_end = map_text.index("\n                    }", elems_start)
    shape_lines = "\n" + ",\n".join(
        json.dumps(name, ensure_ascii=False) + " : " + json.dumps(path, ensure_ascii=False)
        for name, path in paths.items()
    )
    map_text = map_text[:elems_start] + shape_lines + map_text[elems_end:]

    RESOURCE_FILE.write_text(json.dumps(normalized_resources, ensure_ascii=False, indent=3) + "\n", encoding="utf-8")
    BUTTONS_FILE.write_text(buttons_text, encoding="utf-8")
    MAP_FILE.write_text(map_text, encoding="utf-8")


def main() -> None:
    game = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_GAME
    if not (game / "map/provinces.bmp").is_file():
        raise SystemExit(f"Could not find HOI4 map files under: {game}")
    names = load_state_names(game)
    state_provinces = load_state_provinces(game)
    if set(names) != set(state_provinces):
        raise RuntimeError(
            f"State localization and history differ: {len(names)} localized, "
            f"{len(state_provinces)} history files"
        )
    print(f"Reading {len(names)} current states from {game}")
    states, width, height = load_state_raster(game, state_provinces)
    print(f"Tracing {width} x {height} province bitmap")
    paths = build_paths(states, width, height, names)
    if len(paths) != len(names):
        missing = [(state_id, name) for state_id, name in names.items() if name not in paths]
        raise RuntimeError(
            f"Generated {len(paths)} state paths; expected {len(names)}. "
            f"Missing: {missing}"
        )
    print(f"Writing {len(paths)} state outlines")
    update_project(game, paths, names)


if __name__ == "__main__":
    main()
