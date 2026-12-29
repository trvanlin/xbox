# xbox

Xbox achievement tracker: completion, perfect games and franchise progress for one gamertag.

- One page, `index.html`, no build step. It reads `xbox-data.json` from the same folder.
- Ported from the Xbox tab of the home dashboard in December 2026. Same look, same sections.

## How the data stays fresh

- **Xbox numbers:** a GitHub Action (`.github/workflows/update-xbox.yml`) runs `scripts/update_xbox.py` every hour. It makes two calls to OpenXBL (xbl.io) and commits `xbox-data.json` only when something changed. Visiting the page never calls the API.
- **API key:** stored as the repository secret `XBL_API_KEY`. It is never in the code.
- **TrueAchievements counts:** export your list from TrueAchievements, run `python3 scripts/import_ta.py "~/Desktop/TA List.xlsx"` on your Mac, and push `ta-data.json` with GitHub Desktop.
- **Games with no TrueAchievements count yet** (new games): the hourly job looks up the game's achievement count from OpenXBL once and saves it in `ach-totals.json`, at most 5 lookups a run. Xbox 360 games return nothing there, so they need a TrueAchievements import.
- **Release years:** edit `years.json` when a new game shows up without a year.
- **Disc, D2D, Kinect, time played, On the Shelf:** edit the lists near the top of the script in `index.html`, as before.
