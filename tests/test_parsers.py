from datetime import date

import pytest
from bs4 import BeautifulSoup

from parsers import DEFAULT_PARSER, get_parser, parser_chain
from parsers.bycard import BycardParser
from parsers.kinominska import KinominskaParser


def make_spans(*texts):
    html = "".join(f'<span class="button-text">{text}</span>' for text in texts)
    soup = BeautifulSoup(html, "html.parser")
    return soup.find_all("span", class_="button-text")


def test_default_parser_is_bycard():
    assert DEFAULT_PARSER == "bycard"


def test_get_parser_returns_requested_parser():
    assert isinstance(get_parser("bycard", delay=0.5), BycardParser)
    assert isinstance(get_parser("kinominska", delay=0.5), KinominskaParser)


def test_get_parser_uses_default_when_name_is_missing():
    assert isinstance(get_parser(delay=0.5), BycardParser)


def test_get_parser_rejects_unknown_name():
    with pytest.raises(ValueError, match="Unknown parser"):
        get_parser("unknown")


def test_parser_chain_appends_kinominska_fallback_for_bycard():
    assert parser_chain("bycard") == ["bycard", "kinominska"]


def test_parser_chain_has_no_duplicate_for_kinominska():
    assert parser_chain("kinominska") == ["kinominska"]


def test_parser_chain_defaults_to_bycard():
    assert parser_chain() == ["bycard", "kinominska"]


class TestKinominskaHallExtraction:
    def test_hall_is_read_from_zal_label(self):
        assert KinominskaParser._extract_hall(make_spans("21:10", "2D", "Зал 4.")) == 4

    def test_extra_4k_tag_is_not_mistaken_for_hall(self):
        # Regression: spans[2] == "4K" used to produce hall 4 for every session.
        assert (
            KinominskaParser._extract_hall(make_spans("17:10", "2D", "4K", "Зал 2"))
            == 2
        )
        assert (
            KinominskaParser._extract_hall(make_spans("18:30", "2D", "4K", "Зал 1."))
            == 1
        )

    def test_hall_label_is_case_insensitive(self):
        assert KinominskaParser._extract_hall(make_spans("12:00", "2D", "зал 3")) == 3

    def test_missing_hall_label_returns_none(self):
        assert KinominskaParser._extract_hall(make_spans("12:00", "2D")) is None

    def test_numeric_tags_alone_are_not_treated_as_hall(self):
        assert (
            KinominskaParser._extract_hall(make_spans("12:00", "2D", "4K", "IMAX 3D"))
            is None
        )


class TestBycardSchedule:
    def test_best_image_prefers_original(self):
        parser = BycardParser(delay=0)

        assert (
            parser._best_image(
                {"170x240": "small.jpg", "300x430": "medium.jpg", "original": "big.jpg"}
            )
            == "big.jpg"
        )
        assert parser._best_image({"170x240": "small.jpg"}) == "small.jpg"
        assert parser._best_image({"original": "big.jpg"}) == "big.jpg"
        assert parser._best_image("plain.jpg") == "plain.jpg"
        assert parser._best_image(None) is None

    def test_extract_events_handles_list_and_dict_payloads(self):
        parser = BycardParser(delay=0)
        event = {"name": "Фильм", "sessions": []}

        assert parser._extract_events({"data": [{"events": [event]}]}) == [event]
        assert parser._extract_events({"data": {"data": [{"events": [event]}]}}) == [
            event
        ]
        assert parser._extract_events({"data": []}) == []
        assert parser._extract_events({}) == []

    def test_group_by_movie_keeps_sessions_and_poster(self):
        parser = BycardParser(delay=0)
        events = [
            {
                "name": "Фильм",
                "slug": "123-film",
                "image": {"original": "poster.jpg"},
                "sessions": [
                    {"id": 10, "timeStr": "10:00"},
                    {"id": 11, "timeStr": "12:00"},
                ],
            },
            {"name": "Без сеансов", "slug": "124-empty", "sessions": []},
            {"name": "", "slug": "125-no-name", "sessions": [{"id": 12}]},
        ]

        movies = parser._group_by_movie(events)

        assert movies == [
            {
                "title": "Фильм",
                "slug": "123-film",
                "href": "123-film",
                "sessions": [
                    {"time": "10:00", "sid": 10},
                    {"time": "12:00", "sid": 11},
                ],
                "poster_url": "poster.jpg",
            }
        ]

    def test_fetch_schedule_resolves_halls_and_skips_missing_sessions(
        self, monkeypatch
    ):
        parser = BycardParser(delay=0)
        payload = {
            "data": [
                {
                    "events": [
                        {
                            "name": "Фильм",
                            "slug": "123-film",
                            "image": {"original": "poster.jpg"},
                            "sessions": [
                                {"id": 10, "timeStr": "10:00"},
                                {"id": 11, "timeStr": "12:00"},
                                {"id": 12, "timeStr": "14:00"},
                            ],
                        }
                    ]
                }
            ]
        }
        halls = {
            10: ("10:05", 2, True),
            11: (None, None, False),
            12: ("14:00", 1, True),
        }

        monkeypatch.setattr(parser, "_fetch_json", lambda *args, **kwargs: payload)
        monkeypatch.setattr(
            parser, "_fetch_session_hall", lambda session, sid: halls[sid]
        )

        movies = parser.fetch_schedule(object(), date(2026, 12, 7))

        assert movies == [
            {
                "title": "Фильм",
                "slug": "123-film",
                "href": "123-film",
                "sessions": [
                    {"time": "10:05", "hall": 2},
                    {"time": "14:00", "hall": 1},
                ],
                "poster_url": "poster.jpg",
            }
        ]

    def test_fetch_schedule_returns_empty_list_without_events(self, monkeypatch):
        parser = BycardParser(delay=0)
        monkeypatch.setattr(parser, "_fetch_json", lambda *args, **kwargs: {"data": []})

        assert parser.fetch_schedule(object(), date(2026, 12, 7)) == []

    def test_fetch_movie_detail_maps_performance(self, monkeypatch):
        parser = BycardParser(delay=0)
        payload = {
            "performance": {
                "name": "Фильм",
                "image": {"original": "poster.jpg"},
                "genres": [{"name": "Драма"}, {}],
                "minAge": 16,
                "duration": 120,
                "addation": {"country": "США"},
            }
        }
        requested = {}

        def fake_fetch(session, url, params=None):
            requested["url"] = url
            return payload

        monkeypatch.setattr(parser, "_fetch_json", fake_fetch)

        detail = parser.fetch_movie_detail(object(), "123-film")

        assert requested["url"].endswith("/api/v3/pages/events/123-film")
        assert detail == {
            "title": "Фильм",
            "poster_url": "poster.jpg",
            "genres": ["Драма"],
            "age": "16+",
            "duration": "120 мин",
            "country": "США",
        }

    def test_format_helpers(self):
        parser = BycardParser(delay=0)

        assert parser._format_age(None) == ""
        assert parser._format_age(0) == ""
        assert parser._format_age(12) == "12+"
        assert parser._format_duration(None) == ""
        assert parser._format_duration(0) == ""
        assert parser._format_duration(150) == "150 мин"
