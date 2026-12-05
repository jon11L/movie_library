'''
import_data/tests/test_extractors.py
'''
import datetime

from django.test import SimpleTestCase, TestCase

from import_data.tools.tmdb_data_extract_credits import (
    CAST_LIMIT,
    CreditCandidate,
    apply_limit_crew,
    extract_cast,
    extract_crew,
)
from import_data.tools.check_media_validity import check_movie_validity
from media_library.models import Movie

from .factories_media_for_tests import make_movie_payload, make_sparse_movie_payload


# SimpleTestCase = no database access at all (faster). Use it for pure functions.
class ExtractCastTests(SimpleTestCase):

    def test_sorted_by_order_not_by_position_in_payload(self):
        payload = {"cast": [
            {"id": 2, "name": "Second", "order": 1},
            {"id": 1, "name": "First", "order": 0},
        ]}
        names = [c.name for c in extract_cast(payload)]
        self.assertEqual(names, ["First", "Second"])

    def test_members_without_id_or_name_are_skipped(self):
        payload = {"cast": [
            {"id": None, "name": "No id", "order": 0},
            {"id": 5, "name": "", "order": 1},
            {"id": 6, "name": "Valid", "order": 2},
        ]}
        self.assertEqual([c.name for c in extract_cast(payload)], ["Valid"])

    def test_cast_is_capped(self):
        payload = {"cast": [
            {"id": i, "name": f"Actor {i}", "order": i} for i in range(1, 60)
        ]}
        self.assertEqual(len(extract_cast(payload)), CAST_LIMIT)

    def test_empty_or_missing_cast_returns_empty_list(self):
        self.assertEqual(extract_cast({}), [])
        self.assertEqual(extract_cast({"cast": []}), [])


class ExtractCrewTests(SimpleTestCase):

    def _crew(self, job, department, id_=1):
        return {"id": id_, "name": f"Person {id_}", "job": job, "department": department}

    def test_job_in_wrong_department_is_ignored(self):
        payload = {"crew": [self._crew("Director", "Production")]}
        self.assertEqual(extract_crew(payload, "movie"), [])

    def test_screenplay_is_stored_as_writer(self):
        payload = {"crew": [self._crew("Screenplay", "Writing")]}
        result = extract_crew(payload, "movie")
        self.assertEqual([c.job for c in result], ["Writer"])

    def test_unknown_jobs_are_ignored(self):
        payload = {"crew": [self._crew("Best Boy", "Lighting")]}
        self.assertEqual(extract_crew(payload, "movie"), [])

    def test_episode_keeps_only_director_and_writer(self):
        payload = {"crew": [
            self._crew("Director", "Directing", 1),
            self._crew("Producer", "Production", 2),
        ]}
        jobs = [c.job for c in extract_crew(payload, "episode")]
        self.assertEqual(jobs, ["Director"])

    def test_season_keeps_only_production_department(self):
        payload = {"crew": [
            self._crew("Director", "Directing", 1),
            self._crew("Executive Producer", "Production", 2),
        ]}
        jobs = [c.job for c in extract_crew(payload, "season")]
        self.assertEqual(jobs, ["Executive Producer"])


class ApplyLimitCrewTests(SimpleTestCase):

    def _cand(self, tmdb_id, job):
        return CreditCandidate(tmdb_id=tmdb_id, name=f"P{tmdb_id}", job=job)

    def test_directors_capped_at_four_first_come_first_kept(self):
        candidates = [self._cand(i, "Director") for i in range(1, 8)]
        kept = apply_limit_crew(candidates)
        self.assertEqual([c.tmdb_id for c in kept], [1, 2, 3, 4])

    def test_same_person_same_job_not_kept_twice(self):
        candidates = [self._cand(1, "Writer"), self._cand(1, "Writer")]
        self.assertEqual(len(apply_limit_crew(candidates)), 1)

    def test_same_person_can_hold_two_different_jobs(self):
        candidates = [self._cand(1, "Writer"), self._cand(1, "Director")]
        self.assertEqual(len(apply_limit_crew(candidates)), 2)


# TestCase here because an INVALID check may touch the database (see last test).
class MovieValidityTests(TestCase):

    def _processed(self):
        return {
            "director": ["A"],
            "writers": ["B"],
            "cast": [{"name": "C", "role": "D"}],
            "poster_images": ["/p.jpg"],
            "banner_images": ["/b.jpg"],
            "release_date": datetime.date(1999, 3, 31),
            "genre": ["Action"],
            "production": ["Warner"],
            "youtube_trailer": [{"website": "YouTube", "key": "x"}],
            "spoken_languages": ["English"],
        }

    def test_complete_movie_is_valid(self):
        self.assertTrue(check_movie_validity(make_movie_payload(), self._processed()))

    def test_sparse_movie_is_invalid(self):
        self.assertFalse(
            check_movie_validity(make_sparse_movie_payload(), {"release_date": None})
        )

    def test_invalid_data_deletes_the_movie_already_in_db(self):
        # Documents a surprising side effect: the VALIDATOR deletes rows.
        # If you ever move that out of the validator, this test should change.
        Movie.objects.create(title="Broken", tmdb_id=999)
        check_movie_validity(make_sparse_movie_payload(), {"release_date": None})
        self.assertFalse(Movie.objects.filter(tmdb_id=999).exists())