'''
import_data/tests/test_import_movies.py
'''

from unittest.mock import patch

from django.test import TestCase

from import_data.services import set_credits
from import_data.services.create_movies import save_or_update_movie
from media_library.services.populate_jobs import seed_jobs
from .factories_media_for_tests import make_movie_payload, make_sparse_movie_payload
# models
from media_library.models import Genre, Job, MediaCredit, Movie
from person.models import Person


class SaveOrUpdateMovieTests(TestCase):

    def setUp(self):
        # set_credits keeps a module-level cache of {job name: pk} for a whole import.
        # Between tests the database is rolled back but that dict is NOT,
        # so it could hold stale pks. Always clear it.

        # Credits point at Job rows, so they must exist.
        seed_jobs()

        # Replace the network call. Patch the name where it is USED
        # (create_movies.get_api_data), not where it is defined.
        patcher = patch("import_data.services.create_movies.get_api_data")
        self.mock_api = patcher.start() # create fake api calls
        self.addCleanup(patcher.stop)  # always undo the patch after the test
        self.mock_api.return_value = make_movie_payload()

    # ---------------------- creation ----------------------

    def test_creates_movie_with_core_fields(self):
        movie, created = save_or_update_movie(603, None)

        self.assertTrue(created)
        self.assertEqual(Movie.objects.count(), 1)
        if movie:
            self.assertEqual(movie.title, "The Matrix Test")
            self.assertEqual(movie.tmdb_id, 603)
            self.assertEqual(movie.media_type, "movie")
            self.assertEqual(movie.length, 136)
            self.assertEqual(movie.production, ["Warner Bros."])
            self.assertTrue(movie.slug)  # BaseModel.save generated it

    def test_main_poster_and_banner_are_placed_first(self):
        movie, _ = save_or_update_movie(603, None)
        if movie:
            self.assertEqual(movie.poster_images[0], "/poster_main.jpg")
            self.assertEqual(movie.banner_images[0], "/backdrop_main.jpg")

    def test_genres_are_created_and_linked(self):
        movie, _ = save_or_update_movie(603, None)
        if movie:
            names = set(movie.genres.values_list("name", flat=True))
            self.assertEqual(names, {"Action", "Science Fiction"})

    def test_combined_genre_is_split(self):
        # "Sci-Fi & Fantasy" must become two Genre rows (GENRE_NAME_MAP)
        self.mock_api.return_value = make_movie_payload(
            genres=[{"id": 1, "name": "Sci-Fi & Fantasy"}]
        )
        movie, _ = save_or_update_movie(603, None)
        if movie:
            self.assertEqual(
                set(movie.genres.values_list("name", flat=True)),
                {"Science Fiction", "Fantasy"},
            )
        self.assertEqual(Genre.objects.count(), 2)

    def test_credits_and_people_are_created_with_right_jobs(self):
        movie, _ = save_or_update_movie(603, None)

        self.assertEqual(Person.objects.count(), 4)
        if movie:
            self.assertEqual(MediaCredit.objects.filter(media_id=movie.pk).count(), 4)

            jobs = sorted(
                MediaCredit.objects.filter(media_id=movie.pk).values_list(
                    "job__name", flat=True
                )
            )
        self.assertEqual(jobs, ["Actor", "Actor", "Director", "Writer"])

    def test_only_actors_have_a_character_name(self):
        movie, _ = save_or_update_movie(603, None)
        for credit in MediaCredit.objects.filter(media_id=movie.pk).select_related("job"):
            if credit.job.name == "Actor":
                self.assertTrue(credit.character_name)
            else:
                self.assertEqual(credit.character_name, "")

    # ---------------------- re-import ----------------------

    def test_importing_twice_creates_no_duplicates(self):
        first, created_1 = save_or_update_movie(603, None)
        second, created_2 = save_or_update_movie(603, first)

        self.assertTrue(created_1)
        self.assertFalse(created_2)
        self.assertEqual(Movie.objects.count(), 1)
        self.assertEqual(Person.objects.count(), 4)
        self.assertEqual(MediaCredit.objects.count(), 4)

    def test_reimport_updates_changed_fields(self):
        first, _ = save_or_update_movie(603, None)

        self.mock_api.return_value = make_movie_payload(
            vote_average=9.1, vote_count=30000
        )
        second, created = save_or_update_movie(603, first)

        self.assertFalse(created)
        second.refresh_from_db() # reload the field // check for updazed values
        self.assertEqual(second.vote_average, 9.1)
        self.assertEqual(second.vote_count, 30000)

    def test_reimport_with_changed_character_updates_credit_in_place(self):
        first, _ = save_or_update_movie(603, None)

        payload = make_movie_payload()
        payload["credits"]["cast"][0]["character"] = "Thomas Anderson"
        self.mock_api.return_value = payload
        save_or_update_movie(603, first)

        self.assertEqual(MediaCredit.objects.count(), 4)  # nothing added
        self.assertTrue(
            MediaCredit.objects.filter(character_name="Thomas Anderson").exists()
        )
        self.assertFalse(MediaCredit.objects.filter(character_name="Neo").exists())

    # ---------------------- failures ----------------------

    def test_api_failure_saves_nothing(self):
        self.mock_api.return_value = None
        self.assertEqual(save_or_update_movie(603, None), (None, False))
        self.assertEqual(Movie.objects.count(), 0)

    def test_movie_with_too_little_data_is_not_saved(self):
        self.mock_api.return_value = make_sparse_movie_payload()
        self.assertEqual(save_or_update_movie(999, None), (None, False))
        self.assertEqual(Movie.objects.count(), 0)

    def test_failure_while_saving_credits_rolls_back_the_movie(self):
        # The movie and its credits are saved inside one transaction.atomic().
        # If credits blow up, the movie must NOT stay half-saved.
        with patch(
            "import_data.services.create_movies.set_credits_and_people",
            side_effect=RuntimeError("boom"),
        ):
            result = save_or_update_movie(603, None)

        self.assertEqual(result, (None, False))
        self.assertEqual(Movie.objects.count(), 0)
        self.assertEqual(Person.objects.count(), 0)
