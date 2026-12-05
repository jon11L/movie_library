'''
import_data/tests/test_set_credits.py
'''
from django.test import SimpleTestCase, TestCase

from import_data.services.set_credits import check_credits, swipe_update, sync_credits
from import_data.tools.tmdb_data_extract_credits import CreditCandidate
from media_library.models import Job, MediaCredit, Movie, Season, SeasonCredit, Serie
from person.models import Person


def credit(person_id, job_id, character="", pk=None):
    """An unsaved MediaCredit. Enough for logic that only reads/writes attributes."""
    return MediaCredit(pk=pk, person_id=person_id, job_id=job_id, character_name=character)


# ---------------------------------------------------------------------------
# check_credits: pass 1, "what is identical, what is new, what is left over"
# ---------------------------------------------------------------------------
class CheckCreditsTests(SimpleTestCase):

    def test_identical_credit_is_unchanged(self):
        wanted, leftover, unchanged = check_credits(
            [credit(1, 1, "Neo")], [credit(1, 1, "Neo", pk=1)]
        )
        self.assertEqual((wanted, leftover, unchanged), ([], [], 1))

    def test_credit_not_in_db_is_wanted(self):
        wanted, leftover, unchanged = check_credits([credit(1, 1)], [])
        self.assertEqual((len(wanted), leftover, unchanged), (1, [], 0))

    def test_db_credit_missing_from_tmdb_is_leftover(self):
        wanted, leftover, unchanged = check_credits([], [credit(1, 1, pk=1)])
        self.assertEqual((wanted, len(leftover), unchanged), ([], 1, 0))

    def test_changed_character_is_both_wanted_and_leftover(self):
        # check_credits only sorts things; swipe_update then pairs them up
        wanted, leftover, unchanged = check_credits(
            [credit(1, 1, "Thomas")], [credit(1, 1, "Neo", pk=1)]
        )
        self.assertEqual((len(wanted), len(leftover), unchanged), (1, 1, 0))


# ---------------------------------------------------------------------------
# swipe_update: pass 2, "recycle obsolete rows for new credits instead of delete+create"
# returns (to_create, to_delete, to_update)
# ---------------------------------------------------------------------------
class SwipeUpdateTests(SimpleTestCase):

    def test_pairs_by_person_and_job_and_copies_character(self):
        old = credit(1, 1, "Neo", pk=5)
        to_create, to_delete, to_update = swipe_update([credit(1, 1, "Thomas")], [old])

        self.assertEqual((to_create, to_delete), ([], []))
        self.assertEqual(len(to_update), 1)
        self.assertEqual(to_update[0].pk, 5)                 # same row, recycled
        self.assertEqual(to_update[0].character_name, "Thomas")

    def test_pairs_by_index_when_person_differs(self):
        old = credit(1, 1, "Neo", pk=5)
        to_create, to_delete, to_update = swipe_update([credit(2, 1, "Neo")], [old])

        self.assertEqual((to_create, to_delete), ([], []))
        self.assertEqual((to_update[0].pk, to_update[0].person_id), (5, 2))

    def test_more_new_than_obsolete_creates_the_rest(self):
        to_create, to_delete, to_update = swipe_update(
            [credit(2, 1), credit(3, 1)], [credit(1, 1, pk=5)]
        )
        self.assertEqual((len(to_create), len(to_delete), len(to_update)), (1, 0, 1))

    def test_more_obsolete_than_new_deletes_the_rest(self):
        to_create, to_delete, to_update = swipe_update(
            [credit(2, 1)], [credit(1, 1, pk=5), credit(3, 1, pk=6)]
        )
        self.assertEqual((len(to_create), len(to_delete), len(to_update)), (0, 1, 1))
        self.assertEqual(to_delete[0].pk, 6)

    def test_nothing_obsolete_means_everything_is_created(self):
        new = [credit(1, 1)]
        self.assertEqual(swipe_update(new, []), (new, [], []))

    def test_nothing_new_means_obsolete_untouched(self):
        old = [credit(1, 1, pk=5)]
        self.assertEqual(swipe_update([], old), ([], old, []))


# ---------------------------------------------------------------------------
# sync_credits: the whole thing against the database
# ---------------------------------------------------------------------------
def fresh_result():
    return {"tmdb_imported": 0, "db_existing": 0, "unchanged": 0,
            "updated": 0, "created": 0, "deleted": 0}


def cand(tmdb_id, job="Actor", character=""):
    return CreditCandidate(tmdb_id=tmdb_id, name=f"P{tmdb_id}", job=job, character=character)


class SyncCreditsTests(TestCase):

    def setUp(self):
        # first populate the jobs
        for name in Job.JobType.values:
            Job.objects.get_or_create(name=name)

        self.movie = Movie.objects.create(title="M", tmdb_id=1)
        self.p1 = Person.objects.create(full_name="Alice", tmdb_id=1)
        self.p2 = Person.objects.create(full_name="Bob", tmdb_id=2)
        self.p3 = Person.objects.create(full_name="Carol", tmdb_id=3)
        self.people = {1: self.p1.pk, 2: self.p2.pk, 3: self.p3.pk}  # tmdb_id -> pk

    def _sync(self, pending):
        existing = list(MediaCredit.objects.filter(media_id=self.movie.pk))
        return sync_credits(self.movie, "movie", pending, existing, self.people, fresh_result())

    def test_creates_credits_when_none_exist(self):
        result = self._sync([cand(1, "Actor", "Neo"), cand(2, "Director")])

        self.assertEqual(result["created"], 2)
        self.assertEqual(MediaCredit.objects.count(), 2)
        director = MediaCredit.objects.get(job__name="Director")
        self.assertEqual(director.character_name, "")

    def test_second_identical_sync_changes_nothing(self):
        self._sync([cand(1, "Actor", "Neo")])
        pk_before = MediaCredit.objects.get().pk

        result = self._sync([cand(1, "Actor", "Neo")])

        self.assertEqual((result["unchanged"], result["created"], result["updated"]), (1, 0, 0))
        self.assertEqual(MediaCredit.objects.get().pk, pk_before)

    def test_changed_character_is_updated_in_place(self):
        self._sync([cand(1, "Actor", "Neo")])
        pk_before = MediaCredit.objects.get().pk

        result = self._sync([cand(1, "Actor", "Thomas")])

        credit_row = MediaCredit.objects.get()
        self.assertEqual(credit_row.pk, pk_before)
        self.assertEqual(credit_row.character_name, "Thomas")
        self.assertEqual((result["updated"], result["created"], result["deleted"]), (1, 0, 0))

    def test_obsolete_credit_is_recycled_for_a_new_person(self):
        self._sync([cand(1, "Actor", "Neo")])
        pk_before = MediaCredit.objects.get().pk

        result = self._sync([cand(2, "Actor", "Neo")])   # Alice replaced by Bob

        credit_row = MediaCredit.objects.get()
        self.assertEqual((credit_row.pk, credit_row.person_id), (pk_before, self.p2.pk))
        self.assertEqual((result["updated"], result["created"], result["deleted"]), (1, 0, 0))

    def test_extra_obsolete_credit_is_deleted(self):
        self._sync([cand(1, "Actor", "A"), cand(3, "Actor", "C")])
        obj = MediaCredit.objects.order_by("pk").first()
        first_pk = obj.pk

        result = self._sync([cand(2, "Actor", "B")])     # one new, two obsolete

        self.assertEqual(MediaCredit.objects.count(), 1)
        self.assertEqual(MediaCredit.objects.get().pk, first_pk)   # first one recycled
        self.assertEqual(result["deleted"], 1)

    def test_empty_tmdb_payload_never_deletes_existing_credits(self):
        # Guard: a failed/empty API answer must not wipe a media's credits.
        self._sync([cand(1, "Actor", "Neo")])

        result = self._sync([])

        self.assertEqual(MediaCredit.objects.count(), 1)
        self.assertEqual(result["unchanged"], 1)

    def test_season_credits_go_to_the_season_credit_table(self):
        serie = Serie.objects.create(title="S", tmdb_id=10)
        season = Season.objects.create(serie=serie, season_number=1, name="S1")

        sync_credits(
            season, "season",
            [cand(1, "Actor", "Anakin"), cand(2, "Executive Producer")],
            [], self.people, fresh_result(),
        )

        self.assertEqual(SeasonCredit.objects.filter(season=season).count(), 2)
        self.assertEqual(MediaCredit.objects.count(), 0)