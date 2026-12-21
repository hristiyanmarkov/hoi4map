# Hearts of Iron IV Interactive States Map

A static browser map for exploring Hearts of Iron IV states. The current entry point is `index.html`; it uses the SVG map in `mapsvg/js/maps/hoi4map.js` and the map configuration and state overlays in `mapsvg/js/hoi4_buttons.js`.

The state geometry and names now match Hearts of Iron IV **1.20.2.1** (Steam build 27391996). They were generated from the installed game's province bitmap and state files.

Legend filters keep states matching the selected ranges. Multiple ranges in one resource are combined with OR; selections across different resources are combined with AND. Each resource also accepts a custom minimum and maximum, applied with **Apply** or Enter. Select a legend range again to remove it, or use **Reset** to clear all filters.

Clicking a state keeps it highlighted and updates the details panel; selecting another state moves the highlight.

## Run locally

Serve this directory with any static HTTP server, then open the address it prints and navigate to `index.html`. For example, with Python installed:

```powershell
py -m http.server 8000
```

The page fetches state details from `resources/resources.json`, so open it through the HTTP server rather than directly as a file. jQuery and Raphael load from CDNs and need internet access.

## Repository layout

- `index.html` - current map page.
- `mapsvg/css/site.css` - responsive layout and map panel styling.
- `mapsvg/js/maps/hoi4map.js` - SVG state geometry registered with Mapael.
- `mapsvg/js/hoi4_buttons.js` - map controls and legends; loads state areas from `resources/resources.json`.
- `resources/resources.json` - the active state information source.
- `resources/` - the state data JSON and icons used by the page.
- `tools/update_hoi4_map.py` - rebuilds state geometry and names from an installed game copy (requires Python and NumPy).
- `tools/update_hoi4_state_data.py` - refreshes state details from the installed game's base 1936 history (requires Python and NumPy).

The live state data is generated from HOI4 1.20.2.1 state history. The map shows **Manpower** from the game's state manpower values. Conditional DLC history branches are not simulated.

To rebuild the geometry from an installed game copy:

```powershell
python tools/update_hoi4_map.py "F:/SteamLibrary/steamapps/common/Hearts of Iron IV"
python tools/update_hoi4_state_data.py "F:/SteamLibrary/steamapps/common/Hearts of Iron IV"
```
