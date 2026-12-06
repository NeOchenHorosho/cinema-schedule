# AGENTS.md — cinema-schedule

## Architecture
- `make_schedule.py` — main script: image generation + orchestration.
- `magicinfo.py` — Samsung MagicINFO REST API client for uploading/scheduling images.
- `parsers/` — schedule source parsers (`base.py`, `kinominska.py`, `bycard.py`). Each parser implements `fetch_schedule()` and `fetch_movie_detail()`.
- No framework. Functions are module-level or class methods on parser classes.

## Parser selection
- Set `SCHEDULE_PARSER=bycard` (default) or `SCHEDULE_PARSER=kinominska` in `.env`, or pass `--parser`.
- `bycard` is the default in `parsers/__init__.py`; `kinominska` is the automatic fallback when the selected parser raises or returns no movies.
- `parser_chain()` returns the ordered sources; `get_parser()` raises `ValueError` for unknown names.
- Each parser loads its own URL constants internally (not configurable via .env).

## Commands
- `python make_schedule.py` — generate for tomorrow
- `python make_schedule.py --date 27.06.2026` — specific date
- `python make_schedule.py --output ./out --delay 0.5` — custom output/delay
- `python make_schedule.py --parser kinominska` — force a source, no fallback
- `python make_schedule.py --cleanup-days 0` — disable the age-based cleanup
- `pip install -r requirements.txt` — install dependencies (requests, beautifulsoup4, Pillow, python-dotenv)
- MagicINFO integration is controlled via `.env` — copy `.env.example` to `.env` and fill in values.
- Swagger spec at `swagger.json` documents the MagicINFO REST API v1.0.

## Tests and lint
- Unit tests live in `tests/` and run in CI: `uv run pytest` (do not skip them).
- `ruff` is available in the dev dependency group but is not enforced in CI; the codebase has pre-existing BLE001/DTZ findings.
- No typechecker.

## Gotchas
- **Supersampling**: all rendering uses `SCALE = 2`. Layout coordinates are doubled internally, then the image is downscaled via LANCZOS. Keep this in mind when adjusting any pixel values.
- **Font cascade**: looks in `fonts/`, then Windows/Mac/Linux system dirs, then bundled DejaVu. No system font installation needed as long as `fonts/` is present.
- **Cyrillic filenames**: output files like `27 Июня 1.jpg`. Works on modern systems but worth noting.
- **Poster cache**: `cache/` stores downloaded posters by remote filename. Stale if the server reuses filenames—delete `cache/` to force re-download.
- **bycard.by schedule API**: `GET https://webgate.24guru.by/api/v2/schedule/objects/100?time=<ts>&cityId=0` returns `data[].events[]` with `name`, `slug`, `minAge`, `duration`, `image` (multiple sizes + `original`), `genres[].name` and `sessions[]` (`id`, `timeStr`). Sessions are already filtered to the requested day.
- **bycard.by detail API**: `GET https://webgate.24guru.by/api/v3/pages/events/{slug}` returns `performance` with `genres[].name`, `minAge`, `duration`, `image`, and `addation.country` (the only field missing from the schedule API). No auth or special headers needed.
- **bycard.by time param**: `time` is a Unix timestamp for local midnight UTC+3 of the target day (`BycardParser._date_to_timestamp`). The old HTML `?time=` param and JSON-LD `ScreeningEvent` are gone — do not reinstate them.
- **bycard.by hall info**: halls are NOT in the schedule/detail APIs. They come from `GET https://abws.bycard.by/api/v2/frame/session/{sid}` (one request per session). Use `map.hallName` (fall back to `map.name`); a 404 means the session disappeared and it is skipped.
- **kinominska hall parsing**: session buttons contain a variable number of `span.button-text` tags (`2D`, `4K`, …). A fixed index is a bug: `spans[2]` was `"4K"` and produced hall `4`. Always locate the `Зал N` label (`KinominskaParser._extract_hall`), never a numeric tag.
- **Cleanup**: `cleanup_unused_files` runs at the start of every run and deletes by mtime: root `logs-*.txt`, generated `DD <Month> N.jpg` files in the output dir, and poster images in the cache dir. `--cleanup-days 0` disables it.
- **MagicINFO auth**: `POST /MagicInfo/restapi/v2.0/auth` with `{"username":"...","password":"...","grantType":"password"}` returns a JWT. Use it as `api_key` header for all REST API calls.
- **MagicINFO groups**: schedule groups may be nested — the code walks child groups if the target isn't found at the root level.
- **MagicINFO DataTables**: list endpoints return `items.data[]` (not bare `items[]`). Both formats are handled. Schedule items use `programName`/`programId`, not `name`/`id`.
- **MagicINFO v2 events**: schedule events are managed via `GET`/`PUT` on `/restapi/v2.0/dms/content-schedules/{programId}`. The body is the full program object with an `events` array inside `channels[].frame`. Never strip fields from the GET response — only add/replace events.
- **MagicINFO v2 POST broken**: the dedicated `POST .../schedules` endpoint for adding events has a broken `startTime` validator on this server (rejects all formats). Use the full-program PUT instead.
- **Swagger spec v2** at `swagger2.json` contains all v2 endpoints and schemas.
- **MagicINFO auth token**: obtained once per client instance and never refreshed. The script runs for seconds, so token expiry is not an issue. Do not reuse a `MagicInfoClient` across multiple script invocations.
- **Schedule group nesting**: `_get_child_schedule_groups` only searches one level deep (direct children of root groups). This is sufficient for the current server setup.
- **deviceType `LPLAYER`**: not in the swagger2.json `V2ScheduleFilter` enum but accepted by the server. Do not change this value without verifying the server accepts it.
- **contentType `IMAGE`**: not in the swagger2.json `TTV2ScheduleEventResource` enum but accepted by the server. Same caveat as above.
- **V2 schedules must be pre-created**: unlike v1 which auto-created schedules, v2 raises an error if the named schedule doesn't exist. Create schedules via the MagicINFO web UI first.
- **Duration 86399**: event duration is one second short of 24h to avoid overlap with the next day's schedule when `isAllDayPlay: true`.
- **`MAGICINFO_DEVICE_GROUP_ID_1` / `MAGICINFO_DEVICE_GROUP_ID_2`**: optional `.env` variables — one per schedule page. Each schedule is deployed to its own device group. When unset for a schedule, no device group is assigned (re-publish targets all groups associated with the schedule). Re-publish body is always `{"ids": [...]}`, never `{}`.
- **`_delete` helper**: defined but unused. Left in place for potential future use.
