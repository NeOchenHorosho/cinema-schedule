# cinema-schedule
[![CI status](https://gitlab.com/csavss677/cinema-schedule/badges/main/pipeline.svg)](https://gitlab.com/csavss677/cinema-schedule)

Generates cinema schedule images from [bycard.by](https://bycard.by/object/100-kinoteatr-moskva) (default) or [kinominska.by](https://kinominska.by/objects/17) and uploads them to Samsung MagicINFO digital signage.

## Quick start

```
uv sync
uv run make_schedule.py
```

Generates tomorrow's schedule as two 1440×2560 JPG images in the current directory.

## Schedule sources

Set `SCHEDULE_PARSER` in `.env` or pass `--parser`:

| Source | Description |
|--------|-------------|
| `bycard` | **Default.** bycard.by JSON API |
| `kinominska` | kinominska.by HTML schedule |

If the selected parser raises an error or returns no movies, the run automatically retries with `kinominska` as a fallback (unless kinominska is already the selected source).

## Options

| Flag | Default | Description |
|------|---------|-------------|
| `--date DD.MM.YYYY` | tomorrow | Schedule date |
| `--output ./out` | `.` | Output directory for images |
| `--parser bycard\|kinominska` | `SCHEDULE_PARSER` or `bycard` | Schedule source override |
| `--delay 0.5` | `1.0` | Seconds between detail/session requests |
| `--font-dir fonts` | `fonts` | Font files directory |
| `--cache-dir cache` | `cache` | Poster cache directory |
| `--cleanup-days 3` | `3` | Delete logs, generated images and cached posters older than N days (`0` disables) |

Cleanup runs automatically at the start of every run and only touches:

- `logs-*.txt` in the project root
- files matching generated schedule names (`DD <Month> N.jpg`) in the output directory
- cached poster images (`*.jpg`, `*.jpeg`, `*.png`) in the cache directory

## MagicINFO integration

Copy `.env.example` to `.env`, fill in your MagicINFO credentials:

| Variable | Default | Description |
|----------|---------|-------------|
| `MAGICINFO_ENABLED` | `true` | Set to `false` to disable |
| `MAGICINFO_HOST` | `192.168.100.20` | MagicINFO server IP |
| `MAGICINFO_PORT` | `7001` | MagicINFO server port |
| `MAGICINFO_USERNAME` | `admin` | MagicINFO login username |
| `MAGICINFO_PASSWORD` | — | MagicINFO login password |
| `MAGICINFO_CONTENT_GROUP` | `default` | Content group name |
| `MAGICINFO_SCHEDULE_GROUP` | `Расписание` | Schedule group name |
| `MAGICINFO_SCHEDULE_NAME_1` | `Расписание 1` | Name for page 1 schedule |
| `MAGICINFO_SCHEDULE_NAME_2` | `Расписание 2` | Name for page 2 schedule |
| `MAGICINFO_DEVICE_TYPE` | `LPLAYER` | Device type string |
| `MAGICINFO_DEVICE_TYPE_VERSION` | `1.0` | Device type version |
| `MAGICINFO_DEVICE_GROUP_ID_1` / `_2` | — | Optional device group per schedule page |
| `MAGICINFO_DEBUG` | `false` | Verbose API request logging |

Authentication: `POST /MagicInfo/restapi/v2.0/auth` with username/password returns a JWT token. The token is used as the `api_key` header for all REST API calls.

The script uploads generated images, updates content schedule events for the full day, and re-publishes each schedule. Schedules must already exist in MagicINFO (create them once via the web UI).

## Files

- `make_schedule.py` — parsing orchestration + image generation + CLI
- `magicinfo.py` — MagicINFO REST API client
- `parsers/` — `bycard.py` (JSON API) and `kinominska.py` (HTML) sources
- `tests/` — unit tests (`uv run pytest`)
- `swagger.json` / `swagger2.json` — MagicINFO REST API specs
- `.env.example` — config template
- `fonts/` — bundled Montserrat and DejaVu fonts
- `cache/` — downloaded movie posters
- `instagram.png` / `globe.png` — footer icons
