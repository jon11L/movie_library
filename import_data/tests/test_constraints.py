'''
import_data/tests/test_constraints.py
'''
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import TestCase

from media_library.models import (
    Episode, EpisodeCredit, Genre, Job, MediaCredit, Movie, Season, Serie,
)
from person.models import Person


class EpisodeConstraintTests(TestCase):
    """
    Pattern used everywhere below:

        with self.assertRaises(IntegrityError), transaction.atomic():
            <code that must fail>

    The inner atomic() is a savepoint. Without it Postgres marks the whole
    test transaction as broken after the error and every later query fails.
    """

    def setUp(self):
        self.serie = Serie.objects.create(title="Show", tmdb_id=1)
        self.season = Season.objects.create(serie=self.serie, season_number=1, name="S1")

    def test_same_episode_number_twice_in_one_season_is_rejected(self):
        Episode.objects.create(season=self.season, episode_number=1, title="A", tmdb_id=1)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Episode.objects.create(season=self.season, episode_number=1, title="B", tmdb_id=2)

    def test_same_episode_number_in_different_seasons_is_allowed(self):
        season_2 = Season.objects.create(serie=self.serie, season_number=2, name="S2")
        Episode.objects.create(season=self.season, episode_number=1, title="A", tmdb_id=1)
        Episode.objects.create(season=season_2, episode_number=1, title="B", tmdb_id=2)
        self.assertEqual(Episode.objects.count(), 2)

    def test_tmdb_id_must_be_unique(self):
        Episode.objects.create(season=self.season, episode_number=1, title="A", tmdb_id=5)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Episode.objects.create(season=self.season, episode_number=2, title="B", tmdb_id=5)

    def test_many_episodes_may_have_no_tmdb_id(self):
        # NULL is not equal to NULL in a unique index
        Episode.objects.create(season=self.season, episode_number=1, title="A")
        Episode.objects.create(season=self.season, episode_number=2, title="B")
        self.assertEqual(Episode.objects.filter(tmdb_id__isnull=True).count(), 2)

    def test_season_number_is_unique_per_serie(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Season.objects.create(serie=self.serie, season_number=1, name="Dup")

    def test_deleting_a_season_deletes_its_episodes(self):
        Episode.objects.create(season=self.season, episode_number=1, title="A", tmdb_id=1)
        self.season.delete()
        self.assertEqual(Episode.objects.count(), 0)


class MediaCreditConstraintTests(TestCase):

    def setUp(self):
        self.movie = Movie.objects.create(title="Movie", tmdb_id=1)
        self.person = Person.objects.create(full_name="Tom Hanks", tmdb_id=31)
        self.actor = Job.objects.get_or_create(name="Actor")[0]
        self.writer = Job.objects.get_or_create(name="Writer")[0]

    def _credit(self, job, character=""):
        return MediaCredit.objects.create(
            media_id=self.movie.pk, person=self.person, job=job, character_name=character
        )

    def test_exact_duplicate_credit_is_rejected(self):
        self._credit(self.actor, "Forrest")
        with self.assertRaises(IntegrityError), transaction.atomic():
            self._credit(self.actor, "Forrest")

    def test_same_actor_playing_two_characters_is_allowed(self):
        self._credit(self.actor, "Role A")
        self._credit(self.actor, "Role B")
        self.assertEqual(MediaCredit.objects.count(), 2)

    def test_same_person_with_two_different_jobs_is_allowed(self):
        self._credit(self.actor, "Forrest")
        self._credit(self.writer)
        self.assertEqual(MediaCredit.objects.count(), 2)

    def test_job_in_use_cannot_be_deleted(self):
        # BaseCredit.job uses on_delete=PROTECT
        self._credit(self.actor, "Forrest")
        with self.assertRaises(ProtectedError):
            self.actor.delete()

    def test_deleting_the_media_deletes_its_credits(self):
        self._credit(self.actor, "Forrest")
        self.movie.delete()
        self.assertEqual(MediaCredit.objects.count(), 0)

    def test_deleting_a_person_deletes_their_credits(self):
        self._credit(self.actor, "Forrest")
        self.person.delete()
        self.assertEqual(MediaCredit.objects.count(), 0)


class UniqueFieldTests(TestCase):

    def test_person_tmdb_id_is_unique(self):
        Person.objects.create(full_name="A", tmdb_id=1)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Person.objects.create(full_name="B", tmdb_id=1)

    def test_people_without_tmdb_id_may_share_a_name(self):
        # Legacy people migrated by name only: duplicates by name are possible,
        # and the slug logic must keep their slugs unique.
        a = Person.objects.create(full_name="John Smith")
        b = Person.objects.create(full_name="John Smith")
        self.assertNotEqual(a.slug, b.slug)

    def test_movie_tmdb_id_is_unique(self):
        Movie.objects.create(title="A", tmdb_id=1)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Movie.objects.create(title="B", tmdb_id=1)

    def test_genre_name_is_unique(self):
        Genre.objects.create(name="Action", slug="action")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Genre.objects.create(name="Action", slug="action-2")

    def test_job_name_is_unique(self):
        Job.objects.get_or_create(name="Director")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Job.objects.create(name="Director", slug="director-2")