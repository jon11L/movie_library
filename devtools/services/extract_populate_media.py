"""
# Helper function file for:
    person/services/populate_person.py
    media_library/services/populate_jobs.py
    media_library/services/populate_credits.py

HOW THE FILE IS ORGANISED (read it top to bottom)
  1. Settings          the job list and which Season.producer jobs we keep
  2. Generic helpers   tiny tools that know nothing about the database models
  3. Readers           turn ONE kind of legacy JSON into clean (name, ...) values
  4. Table walkers     walk ONE legacy table and produce a uniform stream of rows
  5.  Lookups          get_person_ids
  6. Backward reverse function: (Optional!)
"""

# from django.db import migrations, connection
# from django.core.management.color import no_style
from django.utils.text import slugify
from itertools import islice

# from devtools.services.debug_helper import log_memory
from media_library.models import (
    Movie,
    Serie,
    Season,
    Episode,
    Job,
    MediaCredit,
    SeasonCredit,
    EpisodeCredit,
)
from person.models import Person

import logging
import os
# Configure Logging
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG_DIR = os.path.join(BASE_DIR, "logs")
os.makedirs(LOG_DIR, exist_ok=True)  # Ensure the directory exists
LOG_FILE = os.path.join(LOG_DIR, "transfer_media_credits.log")

logging.basicConfig(
    format="%(asctime)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)

logger = logging.getLogger(__name__)

# ================= 1. Settings =======================
CHUNK = 1000 # rows sent to the database per INSERT

# Season.producer entries look like {"job": "Executive Producer", "name": "X"}.
# Key = the job text lowercased; value = the Job it becomes. A job that is not
# listed here is skipped.
SEASON_CREW_JOBS = {
    # only keeps these type of producers.
    "producer": "Producer",
    "executive producer": "Executive Producer",
    "co-producer": "Co-Producer",
    "co-executive producer": "Co-Producer",
}

# ===========================2. generic helpers ============================
def _clean(text):
    """'  Tom   Hanks ' -> 'Tom Hanks'. Non-strings -> ''."""
    return " ".join(text.split()) if isinstance(text, str) else ""


def unique_slug(name: str, used: set):
    """'Tom Hanks' -> 'tom-hanks', or 'tom-hanks-2' if taken. Not ASCII -> 'person'."""
    base = slugify(name) or "person"
    slug, n = base, 2
    while slug in used:
        slug = f"{base}-{n}"
        n += 1
    used.add(slug)
    return slug


def chunks(iterable, size=CHUNK):
    """
    Cut any iterable into lists of at most `size` items.
    Works lazily: it never builds the full list, so memory stays flat even for
    millions of rows.   _chunks(range(5), 2) -> [0, 1], [2, 3], [4]
    """
    it = iter(iterable)
    while batch := list(islice(it, size)):
        yield batch


def bulk_create(model, objects, **options):
    """
    Save `objects` (any iterable of unsaved model instances) in chunks.
    bulk_create sends 1000 rows in ONE query instead of one query per row.
    `options` is passed to bulk_create (we use ignore_conflicts=True).
    """
    for batch in chunks(objects):

        try:
            model.objects.bulk_create(batch, **options)
        except Exception:
            logger.exception(
                "bulk_create failed for model %s with a batch of %d objects",
                model._meta.label,
                len(batch),
            )
            raise


# ================================ 3. READERS ==================================
# Each reader takes the raw JSON value of ONE legacy field and yields clean values.
# They are generators (`yield`): they hand back one value at a time.
# Your data census showed the fields are always lists of str, or lists of dicts,
# or empty lists. The guard in _items() only protects against surprises.
def _list_items(value):
    """The legacy JSON should be a list. Anything else (None, '', a stray string)
    counts as empty. Without this guard a stray string 'Bob' would be walked
    letter by letter and create people called 'B', 'o', 'b'."""
    return value if isinstance(value, list) else []


def _names(value):
    """
    For director / writer / created_by: a list of strings.
        ["Jason Friedberg", " Aaron  Seltzer "]  ->  "Jason Friedberg", "Aaron Seltzer"
        value: Should be a list of strings.
    """
    for item in _list_items(value):
        name = item.get("name") if isinstance(item, dict) else item
        if isinstance(name, str) and _clean(name):
            yield _clean(name)


def _cast(value):
    """
    For casting / guest_star: a list of dicts. "role" is the character played.
        [{"name": "Dakota Johnson", "role": "Lucy"}]  ->  ("Dakota Johnson", "Lucy")
        value: Should be a list of Dict.
    """
    for item in _list_items(value):
        if isinstance(item, dict) and isinstance(item.get("name"), str) and _clean(item["name"]):
            yield _clean(item["name"]), _clean(str(item.get("role") or ""))


def extract_producer(value):
    """
    For Season.producer: a list of dicts with a "job" and a "name".
        [{"job": "Co-Executive Producer", "name": "James Genn"},
            {"job": "Casting", "name": "Carmen Cuba"}]
      ->  ("James Genn", "Co-Producer")      (Casting is not in SEASON_CREW_JOBS: skipped)
        So if a producer was saved as job:secondary producer gets removed
    """
    for item in _list_items(value):
        if not isinstance(item, dict):
            continue
        job = SEASON_CREW_JOBS.get(str(item.get("job") or "").strip().lower())
        name = item.get("name")
        if job and isinstance(name, str) and _clean(name):
            yield _clean(name), job


def check_character(character):
    """ 
    Ensure that character's name doesn't have more than 255 characters
    """
    if len(character) >= 255:
        character = character[0:254]
    
    return character


def get_person_ids():
    """
    {'tom hanks': 17, ...}  name (casefolded) -> Person id, for people that only
    have a name so far (no tmdb_id).
    casefold() is a stronger lower(): 'Tom Hanks', 'TOM HANKS' and 'tom hanks' all
    give the same key, so they count as one person.
    Used in two places: to skip people that already exist (re-run safe), and to
    find the id of each credit's person.
    """
    rows = Person.objects.all().values_list("pk", "full_name")
    return {name.casefold(): pk for pk, name in rows}


# ============================== 4. TABLE WALKERS ==============================
# One function per legacy table. Each walks the table and yields rows of ONE
# uniform shape, whatever the table:
#
#   one generator per legacy table: (parent_id, job, name, character)
#
#   parent_id       id of the Movie / Serie / Season / Episode the person belongs to
#   job_name        a name from JOB_NAMES
#   person_name     the cleaned name
#   character_name  only for actors, otherwise ''
#
# `.values_list(...)` fetches only the columns we need (not whole objects), and
# `.iterator(chunk_size=...)` streams them from the database in chunks instead of
# loading the whole table.
def _movie_rows():
    print(f"Looping through Movies")
    # Movie = apps.get_model("media_library", "Movie")
    # Movie = apps.get_model("media_library", "Movie")
    rows = (
        Movie.objects.values_list("pk", "director", "writer", "casting")
        .order_by("id")
        .iterator(chunk_size=CHUNK)
    )


# Check but maybe add if statement ensure it is the correct job.
# like, if 


    for pk, director, writer, casting in rows:
        for name in _names(director):
            yield pk, "Director", name, ""
        for name in _names(writer):
            yield pk, "Writer", name, ""
        for name, role in _cast(casting):
            yield pk, "Actor", name, role


def _serie_rows():
    print(f"Looping through Series")
    # Serie = apps.get_model("media_library", "Serie")
    rows = (
        Serie.objects.values_list("pk", "created_by")
        .order_by("id")
        .iterator(chunk_size=CHUNK)
    )

    for pk, created_by in rows:
        for name in _names(created_by):
            yield pk, "Creator", name, ""


def _season_rows():
    print(f"Looping through Seasons")
    # Season = apps.get_model("media_library", "Season")
    rows = (
        Season.objects.values_list("pk", "casting", "producer")
        .order_by("id")
        .iterator(chunk_size=CHUNK)
    )

    for pk, casting, producer in rows:
        for name, role in _cast(casting):
            yield pk, "Actor", name, role
        for name, job in extract_producer(producer):
            yield pk, job, name, ""


def _episode_rows():
    print(f"Looping through Episodes")
    # Episode = apps.get_model("media_library", "Episode")
    rows = (
        Episode.objects.values_list("pk", "director", "writer", "guest_star")
        .order_by("id")
        .iterator(chunk_size=CHUNK)
    )

    for pk, director, writer, guest_star in rows:
        for name in _names(director):
            yield pk, "Director", name, ""
        for name in _names(writer):
            yield pk, "Writer", name, ""
        for name, role in _cast(guest_star):  # guest stars are Actors on the episode
            yield pk, "Actor", name, role


# (rows generator, credit model it fills, column that points at the parent)
# The map used by both passes:
#   (walker for the legacy table,  credit model it fills,  column pointing at the parent)
# Movie and Serie both fill MediaCredit because a Movie / Serie IS a Media.
def get_sources():
    '''
    Provide the map matching source-target
    Origin model - target model - point_to_parent
    '''
    sources = [
        (_movie_rows,   MediaCredit,   "media_id"),
        (_serie_rows,   MediaCredit,   "media_id"),
        (_season_rows,  SeasonCredit,  "season_id"),
        (_episode_rows, EpisodeCredit, "episode_id"),
    ]
    return sources
