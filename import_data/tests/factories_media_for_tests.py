"""
import_data/tests/factories_media_for_tests.py

Fake TMDB data used by the import tests.

Keeping the payloads here means a test only states what is DIFFERENT
about its case (via overrides), which keeps the tests short and readable.

Fake TMDB movie /serie / season / episode payloads
(episodes come from factories.make_episode_payload).
"""


def make_movie_payload(**overrides) -> dict:
    """A complete, valid TMDB movie-detail response (passes check_movie_validity)."""
    data = {
        "id": 603,
        "imdb_id": "tt0133093",
        "title": "The Matrix Test",
        "original_title": "The Matrix Test",
        "overview": "A hacker discovers reality is a simulation.",
        "tagline": "Welcome to the Real World.",
        "release_date": "1999-03-31",
        "runtime": 136,
        "status": "Released",
        "budget": 63_000_000,
        "revenue": 463_517_383,
        "vote_average": 8.2,
        "vote_count": 25000,
        "popularity": 80.5,
        "origin_country": ["US"],
        "original_language": "en",
        "spoken_languages": [{"english_name": "English"}],
        "production_companies": [{"name": "Warner Bros."}],
        "genres": [
            {"id": 28, "name": "Action"},
            {"id": 878, "name": "Science Fiction"},
        ],
        "poster_path": "/poster_main.jpg",
        "backdrop_path": "/backdrop_main.jpg",
        "images": {
            "posters": [{"file_path": "/poster_2.jpg"}],
            "backdrops": [{"file_path": "/backdrop_2.jpg"}],
        },
        "videos": {
            "results": [
                {"site": "YouTube", "type": "Trailer", "key": "abc123"},
            ]
        },
        "credits": {
            "cast": [
                {
                    "id": 1,
                    "name": "Keanu Reeves",
                    "character": "Neo",
                    "order": 0,
                    "gender": 2,
                    "popularity": 50.0,
                    "profile_path": "/keanu.jpg",
                },
                {
                    "id": 2,
                    "name": "Carrie-Anne Moss",
                    "character": "Trinity",
                    "order": 1,
                    "gender": 1,
                    "popularity": 30.0,
                    "profile_path": "/carrie.jpg",
                },
            ],
            "crew": [
                {
                    "id": 10,
                    "name": "Lana Wachowski",
                    "job": "Director",
                    "department": "Directing",
                    "gender": 1,
                    "popularity": 10.0,
                    "profile_path": None,
                },
                {
                    "id": 11,
                    "name": "Lilly Wachowski",
                    "job": "Writer",
                    "department": "Writing",
                    "gender": 1,
                    "popularity": 9.0,
                    "profile_path": None,
                },
            ],
        },
    }
    data.update(overrides)
    return data


def make_sparse_movie_payload() -> dict:
    """Almost nothing: must FAIL check_movie_validity and never be saved."""
    return {"id": 999, "title": "Broken", "images": {}, "credits": {}}


def make_serie_payload(**overrides) -> dict:
    """A complete, valid TMDB tv-detail response (passes check_serie_validity)."""
    data = {
        "id": 4194,
        "name": "Star Wars: The Clone Wars Test",
        "original_name": "Star Wars: The Clone Wars Test",
        "overview": "War across the galaxy.",
        "tagline": "A galaxy at war.",
        "status": "Ended",
        "origin_country": ["US"],
        "original_language": "en",
        "spoken_languages": [{"english_name": "English"}],
        "production_companies": [{"name": "Lucasfilm"}],
        "created_by": [{"id": 77, "name": "George Lucas", "gender": 2, "profile_path": None}],
        "genres": [
            {"id": 16, "name": "Animation"},
            {"id": 10765, "name": "Sci-Fi & Fantasy"},   # must be split in two
        ],
        "first_air_date": "2008-10-03",
        "last_air_date": "2020-05-04",
        "vote_average": 8.4,
        "vote_count": 1500,
        "popularity": 90.0,
        "poster_path": "/serie_poster.jpg",
        "backdrop_path": "/serie_backdrop.jpg",
        "images": {
            "posters": [{"file_path": "/sp2.jpg"}],
            "backdrops": [{"file_path": "/sb2.jpg"}],
        },
        "external_ids": {"imdb_id": "tt0458290"},
        "seasons": [{"season_number": 0}, {"season_number": 1}],
    }
    data.update(overrides)
    return data


def make_season_payload(tmdb_id: int, season_number: int, name: str | None = None,
                        episodes: list | None = None, **overrides) -> dict:
    data = {
        "id": tmdb_id,
        "season_number": season_number,
        "name": name or f"Season {season_number}",
        "overview": "",
        "poster_path": "/season_poster.jpg",
        "images": {"posters": []},
        "videos": {"results": [{"site": "YouTube", "type": "Trailer", "key": "t1"}]},
        "credits": {
            "cast": [
                {"id": 201, "name": "Matt Lanter", "character": "Anakin Skywalker",
                 "order": 0, "known_for_department": "Acting", "gender": 2,
                 "popularity": 20.0, "profile_path": None},
            ],
            "crew": [
                {"id": 202, "name": "Dave Filoni", "job": "Executive Producer",
                 "department": "Production", "gender": 2, "popularity": 5.0,
                 "profile_path": None},
            ],
        },
        "episodes": episodes or [],
    }
    data.update(overrides)
    return data


def make_episode_payload(tmdb_id: int, number: int, name: str | None = None) -> dict:
    """One entry of season_data['episodes'] as TMDB returns it."""
    return {
        "id": tmdb_id,
        "episode_number": number,
        "name": name or f"Episode tmdb {tmdb_id}",
        "overview": "",
        "runtime": 22,
        "air_date": "2020-01-01",
        "still_path": None,
        "guest_stars": [],
        "crew": [],
    }
