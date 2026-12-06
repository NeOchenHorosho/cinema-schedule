"""Parser for bycard.by cinema schedules (webgate JSON API + session API)."""

import re
import time
from datetime import datetime, timedelta, timezone

from .base import BaseParser, logger

API_BASE = "https://webgate.24guru.by"
OBJECT_ID = 100  # Кинотеатр Москва
SESSION_API = "https://abws.bycard.by/api/v2/frame/session"

TZ = timezone(timedelta(hours=3))


class BycardParser(BaseParser):
    def fetch_schedule(self, session, date_obj):
        ts = self._date_to_timestamp(date_obj)
        url = f"{API_BASE}/api/v2/schedule/objects/{OBJECT_ID}"
        logger.info("Fetching schedule: %s?time=%s", url, ts)
        payload = self._fetch_json(session, url, params={"time": ts, "cityId": 0})

        events = self._extract_events(payload)
        movies = self._group_by_movie(events)

        for movie in movies:
            valid = []
            for sess in movie["sessions"]:
                sid = sess.pop("sid", None)
                if sid is not None:
                    time.sleep(self.delay)
                    time_str, hall, exists = self._fetch_session_hall(session, sid)
                    if not exists:
                        continue
                    if time_str:
                        sess["time"] = time_str
                    sess["hall"] = hall
                valid.append(sess)
            movie["sessions"] = valid

        return [movie for movie in movies if movie["sessions"]]

    def _date_to_timestamp(self, date_obj):
        dt = datetime(date_obj.year, date_obj.month, date_obj.day, tzinfo=TZ)
        return int(dt.timestamp())

    def _fetch_json(self, session, url, params=None):
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0 Safari/537.36"
            ),
            "Accept": "application/json",
        }
        r = session.get(url, headers=headers, params=params, timeout=30)
        r.raise_for_status()
        return r.json()

    def _extract_events(self, payload):
        data = payload.get("data") or []
        if isinstance(data, dict):
            data = data.get("data") or []

        events = []
        for obj in data:
            if isinstance(obj, dict):
                events.extend(obj.get("events") or [])
        return events

    def _group_by_movie(self, events):
        movies = []

        for event in events:
            if not isinstance(event, dict):
                continue
            name = event.get("name") or ""
            slug = event.get("slug") or ""
            if not name or not slug:
                continue

            sessions = []
            for session in event.get("sessions") or []:
                session_data = {"time": session.get("timeStr") or ""}
                if session.get("id") is not None:
                    session_data["sid"] = session["id"]
                sessions.append(session_data)

            if not sessions:
                continue

            movies.append(
                {
                    "title": name,
                    "slug": slug,
                    "href": slug,
                    "sessions": sessions,
                    "poster_url": self._best_image(event.get("image")),
                }
            )

        return movies

    def _best_image(self, image):
        """Return the largest available image URL from an API image dict."""
        if isinstance(image, str):
            return image
        if not isinstance(image, dict):
            return None

        for key in ("original", "300x430", "240x340", "170x240"):
            if image.get(key):
                return image[key]
        return next((value for value in image.values() if value), None)

    def _fetch_session_hall(self, session, sid):
        try:
            r = session.get(f"{SESSION_API}/{sid}", timeout=30)
            if r.status_code == 404:
                return (None, None, False)
            r.raise_for_status()
            data = r.json()
            map_info = data.get("map") or {}
            hall_name = map_info.get("hallName") or map_info.get("name") or ""
            hall_match = re.search(r"(\d+)", hall_name)
            hall = int(hall_match.group(1)) if hall_match else None
            return (data.get("timeSpendingTimeStr", ""), hall, True)
        except Exception as e:
            logger.warning("Failed to fetch hall for session %s: %s", sid, e)
            return (None, None, True)

    def fetch_movie_detail(self, session, href):
        slug = href.strip("/").split("/")[-1]
        url = f"{API_BASE}/api/v3/pages/events/{slug}"
        payload = self._fetch_json(session, url)
        performance = payload.get("performance") or {}

        return {
            "title": performance.get("name", ""),
            "poster_url": self._best_image(performance.get("image")),
            "genres": [
                genre.get("name", "")
                for genre in performance.get("genres") or []
                if genre.get("name")
            ],
            "age": self._format_age(performance.get("minAge")),
            "duration": self._format_duration(performance.get("duration")),
            "country": self._extract_country(performance),
        }

    def _format_age(self, age):
        try:
            value = int(age)
        except (TypeError, ValueError):
            return ""
        return f"{value}+" if value > 0 else ""

    def _format_duration(self, minutes):
        try:
            value = int(minutes)
        except (TypeError, ValueError):
            return ""
        return f"{value} мин" if value > 0 else ""

    def _extract_country(self, performance):
        addation = performance.get("addation") or {}
        country = addation.get("country") or performance.get("country") or ""
        return country.strip()
