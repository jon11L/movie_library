'''
import_data/tests/test_import_series.py
'''
from unittest.mock import patch

from django.test import TestCase

from import_data.services import set_credits
from import_data.services.create_series import save_or_update_series
from media_library.services.populate_jobs import seed_jobs

from media_library.models import (
    Episode, EpisodeCredit, Job, MediaCredit, Season, SeasonCredit, Serie,
)
from person.models import Person

from .factories_media_for_tests import (
    make_serie_payload,
    make_season_payload,
    make_episode_payload,
)

def episode_with_credits(tmdb_id, number):
    """An episode payload with one director and one guest star."""
    ep = make_episode_payload(tmdb_id, number)
    ep["crew"] = [{"id": 50, "name": "Dir Person", "job": "Director",
                   "department": "Directing", "gender": 0, "popularity": 1.0,
                   "profile_path": None}]
    ep["guest_stars"] = [{"id": 60, "name": "Guest Star", "character": "Bob", "order": 0,
                          "known_for_department": "Acting", "gender": 0,
                          "popularity": 1.0, "profile_path": None}]
    return ep


class SaveOrUpdateSeriesTests(TestCase):
    """
    Full import, mocked API. The fake API answers:
        query_type='serie'  -> self.serie_payload
        query_type='season' -> self.season_payloads[season_number]
    Tests may modify those attributes between two imports to simulate TMDB changing.
    """

    def setUp(self):
        # Credits point at Job rows, so they must exist.
        seed_jobs()

        self.serie_payload = make_serie_payload()
        self.season_payloads = {
            0: make_season_payload(9000, 0, "Specials", episodes=[
                make_episode_payload(10, 1),
                make_episode_payload(11, 2),
                make_episode_payload(12, 3),
            ]),
            1: make_season_payload(9001, 1, episodes=[
                make_episode_payload(20, 1),
                episode_with_credits(21, 2),   # credits on the LAST episode on purpose
            ]),
        }

        api = patch("import_data.services.create_series.get_api_data", side_effect=self._fake_api)
        api.start()
        self.addCleanup(api.stop)

        # get_seasons sleeps 0.75s per season; no need to wait in tests
        sleep = patch("import_data.services.create_series.time.sleep")
        sleep.start()
        self.addCleanup(sleep.stop)

    def _fake_api(self, **kwargs):
        if kwargs["query_type"] == "serie":
            return self.serie_payload
        if kwargs["query_type"] == "season":
            return self.season_payloads.get(kwargs["season_number"])

    def _episode_numbers(self, season_tmdb_id):
        return dict(
            Episode.objects.filter(season__tmdb_id=season_tmdb_id)
            .values_list("tmdb_id", "episode_number")
        )

    # ---------------------- creation ----------------------

    def test_creates_serie_seasons_and_episodes(self):
        serie, created = save_or_update_series(4194)

        self.assertTrue(created)
        self.assertEqual(Serie.objects.count(), 1)
        self.assertEqual(Season.objects.count(), 2)
        self.assertEqual(Episode.objects.count(), 5)
        self.assertEqual(serie.title, "Star Wars: The Clone Wars Test")
        self.assertEqual(serie.media_type, "serie")
        self.assertEqual(serie.release_date.year, 2008)   # Serie.save copies first_air_date

    def test_genres_are_created_and_combined_genre_is_split(self):
        serie, _ = save_or_update_series(4194)
        self.assertEqual(
            set(serie.genres.values_list("name", flat=True)),
            {"Animation", "Science Fiction", "Fantasy"},
        )

    def test_creator_becomes_a_media_credit(self):
        serie, _ = save_or_update_series(4194)
        credits = MediaCredit.objects.filter(media_id=serie.pk)
        self.assertEqual([(c.job.name, c.person.full_name) for c in credits],
                         [("Creator", "George Lucas")])

    def test_each_season_gets_actor_and_producer_credits(self):
        save_or_update_series(4194)
        self.assertEqual(SeasonCredit.objects.count(), 4)
        for season in Season.objects.all():
            jobs = set(season.credits.values_list("job__name", flat=True))
            self.assertEqual(jobs, {"Actor", "Executive Producer"})

    def test_episode_credits_are_created(self):
        save_or_update_series(4194)
        jobs = sorted(EpisodeCredit.objects.values_list("job__name", flat=True))
        self.assertEqual(jobs, ["Actor", "Director"])
        self.assertEqual(
            EpisodeCredit.objects.get(job__name="Actor").character_name, "Bob"
        )

    def test_slugs_are_generated(self):
        serie, _ = save_or_update_series(4194)
        self.assertTrue(serie.slug)
        self.assertFalse(Season.objects.filter(slug__isnull=True).exists())
        self.assertFalse(Episode.objects.filter(slug__isnull=True).exists())

    # ---------------------- re-import ----------------------

    def test_reimport_creates_no_duplicates(self):
        save_or_update_series(4194)
        _, created = save_or_update_series(4194)

        self.assertFalse(created)
        self.assertEqual(
            (Serie.objects.count(), Season.objects.count(), Episode.objects.count()),
            (1, 2, 5),
        )
        self.assertEqual(MediaCredit.objects.count(), 1)
        self.assertEqual(SeasonCredit.objects.count(), 4)
        self.assertEqual(EpisodeCredit.objects.count(), 2)
        self.assertEqual(Person.objects.count(), 5)   # 77, 201, 202, 50, 60

    def test_reimport_after_tmdb_renumbers_episodes(self):
        # The original production bug, through the whole import path.
        save_or_update_series(4194)
        self.assertEqual(self._episode_numbers(9001), {20: 1, 21: 2})

        self.season_payloads[1]["episodes"] = [
            episode_with_credits(21, 1),
            make_episode_payload(20, 2),
        ]
        result = save_or_update_series(4194)

        self.assertIsNotNone(result[0])
        self.assertEqual(self._episode_numbers(9001), {21: 1, 20: 2})

    # ---------------------- failures ----------------------

    def test_invalid_serie_is_not_saved(self):
        self.serie_payload = {"id": 1, "name": "Broken", "images": {}}
        self.assertEqual(save_or_update_series(1), (None, False))
        self.assertEqual(Serie.objects.count(), 0)

    def test_api_failure_saves_nothing(self):
        self.serie_payload = None
        self.assertEqual(save_or_update_series(4194), (None, False))
        self.assertEqual(Serie.objects.count(), 0)

    # ---------------------------------------------------------------------
    # The two tests below target SUSPECTED BUGS found while reading the code.
    # If they fail, that is the test doing its job: fix the code, not the test.
    # ---------------------------------------------------------------------

    def test_main_banner_not_duplicated(self):
        # create_series uses `if backdrop_path:` where the movie code checks
        # membership first, so a backdrop already in the list gets inserted twice.
        self.serie_payload = make_serie_payload(images={
            "posters": [],
            "backdrops": [{"file_path": "/serie_backdrop.jpg"}, {"file_path": "/sb2.jpg"}],
        })
        serie, _ = save_or_update_series(4194)
        self.assertEqual(serie.banner_images, ["/serie_backdrop.jpg", "/sb2.jpg"])

    def test_episode_credits_saved_when_only_first_episode_has_credits(self):
        # set_episodes_credits_and_people checks `pending_credits` (the LAST episode's)
        # instead of `all_credits`, so earlier episodes' credits may be skipped.
        self.season_payloads[1]["episodes"] = [
            episode_with_credits(21, 1),
            make_episode_payload(20, 2),     # last episode, no credits
        ]
        save_or_update_series(4194)
        self.assertEqual(EpisodeCredit.objects.count(), 2)
