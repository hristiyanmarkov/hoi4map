# Hearts of Iron IV Interactive States Map

A static browser atlas for exploring Hearts of Iron IV states and countries. Open `index.html` for the state map or `countries.html` for the country map. Both use the shared geometry in `mapsvg/js/maps/hoi4map.js`.

The state geometry and names now match Hearts of Iron IV **1.20.2.1** (Steam build 27391996). They were generated from the installed game's province bitmap and state files.

Legend filters keep states matching the selected ranges. Multiple ranges in one resource are combined with OR; selections across different resources are combined with AND. Resources, victory points, and manpower accept custom minimum and maximum values, applied with **Apply** or Enter. Select a legend range again to remove it, or use **Reset** to clear all filters.

Clicking a state keeps it highlighted and updates the details panel; selecting another state moves the highlight.

The country map groups states by their 1936 owner. Its political mode uses the game's country colors; other modes show faction membership or shade countries by manpower, victory points, factories, or base resources. Countries without a starting faction are labeled **No faction**.

## Run locally

Serve this directory with any static HTTP server, then open the address it prints and navigate to `index.html`. For example, with Python installed:

```powershell
py -m http.server 8000
```

The page fetches state details from `resources/resources.json`, so open it through the HTTP server rather than directly as a file. jQuery and Raphael load from CDNs and need internet access.

## Repository layout

- `index.html` - current map page.
- `countries.html` - country political and resource map.
- `mapsvg/css/site.css` - responsive layout and map panel styling.
- `mapsvg/js/maps/hoi4map.js` - SVG state geometry registered with Mapael.
- `mapsvg/js/hoi4_buttons.js` - map controls and legends; loads state areas from `resources/resources.json`.
- `mapsvg/js/country_map.js` - country search, selection, details, and map modes.
- `resources/resources.json` - the active state information source.
- `resources/countries.json` - country totals aggregated from state ownership.
- `resources/` - state and country data, resource icons, and country flags used by the pages.
- `tools/update_hoi4_map.py` - rebuilds state geometry and names from an installed game copy (requires Python and NumPy).
- `tools/update_hoi4_state_data.py` - refreshes state details, country totals, 1936 faction membership, country colors, owner flags, and base icons from the installed game (requires Python and NumPy).

The live state data is generated from HOI4 1.20.2.1 state history and province definitions. State details include dominant terrain, coastal access, forts, anti-air, radar, synthetic refineries, and fuel silos. The state map includes terrain and coastal filters. Conditional DLC history branches are not simulated.

To rebuild the geometry from an installed game copy:

```powershell
python tools/update_hoi4_map.py "F:/SteamLibrary/steamapps/common/Hearts of Iron IV"
python tools/update_hoi4_state_data.py "F:/SteamLibrary/steamapps/common/Hearts of Iron IV"
```
