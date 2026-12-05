'''
import_data/tests/test_import_episodes.py
'''
from unittest.mock import patch

from django.test import TestCase

from import_data.services.create_series import get_episodes
from media_library.models import Episode, Season, Serie

from .factories_media_for_tests import make_episode_payload


class GetEpisodesTests(TestCase):
    """
    Regression tests for the "IntegrityError on (season_id, episode_number)" bug:
    TMDB renumbers episodes, and the unique constraint is checked row by row.
    """

    def setUp(self):
        self.serie = Serie.objects.create(title="Clone Wars", tmdb_id=4194)
        self.season = Season.objects.create(
            serie=self.serie, season_number=0, name="Specials"
        )

        # These tests target the Episode rows only, so skip the credits step.
        patcher = patch("import_data.services.create_series.set_episodes_credits_and_people")
        patcher.start()
        self.addCleanup(patcher.stop)

    # ---- helpers ----
    def _create(self, *pairs):
        """Create DB episodes from (tmdb_id, episode_number) pairs."""
        for tmdb_id, number in pairs:
            Episode.objects.create(
                season=self.season, tmdb_id=tmdb_id,
                episode_number=number, title=f"Old {tmdb_id}", # name not title
            )

    def _numbers_by_tmdb(self):
        # to compare with 
        return dict(
            Episode.objects.filter(season=self.season)
            .values_list("tmdb_id", "episode_number")
        )


    # -------- tests ---------
    def test_creates_new_episodes(self):
        get_episodes(
            [make_episode_payload(10, 1), make_episode_payload(20, 2)], self.season
        )
        self.assertEqual(self._numbers_by_tmdb(), {10: 1, 20: 2})

    def test_renumbering_chain_does_not_violate_unique_constraint(self):
        # DB:   tmdb10=1, tmdb20=2, tmdb30=3
        # TMDB: tmdb20=1, tmdb30=2, tmdb10=3, plus a new tmdb40=4
        # Row tmdb10 (lowest pk) wants 3, but tmdb30 still holds 3 -> the old bug.
        self._create((10, 1), (20, 2), (30, 3))

        get_episodes(
            [
                make_episode_payload(20, 1),
                make_episode_payload(30, 2),
                make_episode_payload(10, 3),
                make_episode_payload(40, 4),
            ],
            self.season,
        )

        self.assertEqual(self._numbers_by_tmdb(), {20: 1, 30: 2, 10: 3, 40: 4})

    def test_swap_of_two_episodes(self):
        self._create((10, 1), (20, 2))
        get_episodes(
            [make_episode_payload(10, 2), make_episode_payload(20, 1)], self.season
        )
        self.assertEqual(self._numbers_by_tmdb(), {10: 2, 20: 1})

    def test_existing_rows_keep_their_pk(self):
        # Matched by tmdb_id => updated in place, not deleted and recreated.
        self._create((10, 1), (20, 2))
        pk_before = Episode.objects.get(tmdb_id=10).pk

        get_episodes(
            [make_episode_payload(10, 2), make_episode_payload(20, 1)], self.season
        )

        self.assertEqual(Episode.objects.get(tmdb_id=10).pk, pk_before)

    def test_episode_missing_from_tmdb_is_deleted(self):
        self._create((10, 1), (99, 2))
        get_episodes([make_episode_payload(10, 1)], self.season)
        self.assertEqual(self._numbers_by_tmdb(), {10: 1})

    def test_stale_episode_does_not_block_a_number_needed_by_another(self):
        # tmdb99 (stale) sits on number 2, tmdb10 needs number 2.
        self._create((10, 1), (99, 2))
        get_episodes([make_episode_payload(10, 2)], self.season)
        self.assertEqual(self._numbers_by_tmdb(), {10: 2})

    def test_fields_are_updated(self):
        self._create((10, 1))
        get_episodes([make_episode_payload(10, 1, name="New title")], self.season)
        self.assertEqual(Episode.objects.get(tmdb_id=10).title, "New title")

    def test_two_tmdb_episodes_with_same_number_do_not_crash(self): #it will crash,i think...
        # Bad payload: same number twice. Must not raise IntegrityError.
        get_episodes(
            [make_episode_payload(10, 1), make_episode_payload(20, 1)], self.season
        )
        self.assertEqual(Episode.objects.filter(season=self.season).count(), 1)

    def test_running_twice_gives_the_same_result(self):
        payload = [make_episode_payload(10, 2), make_episode_payload(20, 1)]
        self._create((10, 1), (20, 2))

        get_episodes(payload, self.season)
        first = self._numbers_by_tmdb()
        get_episodes(payload, self.season)

        self.assertEqual(self._numbers_by_tmdb(), first)
        self.assertEqual(Episode.objects.filter(season=self.season).count(), 2)

    def test_slugs_are_generated_for_new_episodes(self):
        get_episodes([make_episode_payload(10, 1)], self.season)
        self.assertTrue(Episode.objects.get(tmdb_id=10).slug)