"""
DATA MIGRATION:
Creates one Person per distinct name found anywhere in the legacy data
(Movie / Serie / Season / Episode). Safe to re-run: names already in the
Person table are skipped.

    Movie.director / writer / casting
    Serie.created_by        
    Season.casting                        
    Season.producer [{job, name}, ...]
    Episode.director / writer             
    Episode.guest_star                    

1 - Person populate:
loop over the different Media (Movie, season etc..) 
and Fetch the names in Casting, Director, Producer, writer, guest_star etc..

-- IMPORTANT:
This only save Unique names as, import of Person external data aren't set yet.
Keep names unique until import of Person to get IDs is done.

Pass the objects in chunks with iterator to not overwhelm memory. Use bulk_create.


2- Reversing Migrations!
loop over all the model listed and delete their rows.
connect to db via django.db connection
reset all Ids to 1.
BECAREFUL!
reversing the migration entirely deletes any data/rows of models listed in models_to_clear[]

  * Season.producer holds many kinds of jobs (Casting, Production Supervisor, ...).
    Only the ones in SEASON_CREW_JOBS are kept. The rest stay in the legacy field,
    and come back from TMDB if you whitelist them later and re-import.
  * Duplicates (e.g. writer ["A", "A"], or the same name spelled with different
    spaces/case) are dropped by the database itself: the credit tables have a
    unique constraint and we insert with ignore_conflicts=True.
  * Re-running is safe for the same reason (nothing is created twice).

    THINGS TO KNOW
      * Migrated people only have a name (tmdb_id is empty). The importer matches them
        to real TMDB people the next time each media is imported.
"""

from core.tools.helper_reusable_function import unique_slug, get_all_exist_slugs
from devtools.services.debug_helper import _log_memory
from devtools.services.extract_populate_media import (
    get_sources,
    bulk_create,
    get_person_ids,
#    unique_slug,
)
# models
from ..models import Person

# ================= 1. Settings =======================
BATCH_SIZE = 20000 # What amount 'names' will hold at most before flushing to bulk_create

# Season.producer entries look like {"job": "Executive Producer", "name": "X"}.
# Key = the job lowercased; value = the Job it becomes. 
# Jobs that are not listed here are skipped.
SEASON_CREW_JOBS = {
    # allow to exclude unwanted job set in Season.producer
    "producer": "Producer",
    "executive producer": "Executive Producer",
    "co-producer": "Co-Producer",
    "co-executive producer": "Co-Producer",
}

# ===========================2. generic helpers ============================
def flush_names(exist: set, names:dict, used_slugs):
    '''
        Helper function to send names bulk create and flush the dictionary. <br>
        to prevent from growing too large  
    '''
    if not names:
        return
    print(f"batch count processed: {len(names)}.")

    new_people = (
        Person(full_name=name, slug=unique_slug(name, used_slugs))
        for key, name in names.items()
        if key not in exist
    ) # loop over Person's name and existing slugs to create unique slugs
    
    bulk_create(Person, new_people)
    # append the new retained names to list of already existing names.
    exist.update(list(names.keys()))
    names.clear() # Empty names for the 2nd set 


# Actual function that starts the run.
def create_people():
    """
    Populate Person model. <br>
    Create one Person per distinct name found anywhere in the legacy data.
    """
    print(f"-- Populating Person's model starts")
    person = Person.objects.all()

    # Key: casefolded name (to detect "same person, different spelling"),
    # value: the first spelling we met (that is the one we save).
    existing_pers = set(get_person_ids().keys())  # people from an earlier run, does not create them twice 
    # used_slugs = set(person.values_list('slug', flat=True))
    used_slugs = get_all_exist_slugs(person)

    names = {}
    
    # Pass over every legacy table, keep one spelling per case-insensitive name.
    for rows, _credit_model, _column in get_sources():
        _log_memory(f"...")
        for _parent, _job, name, _role in rows():  # `_x` = value not needed here
            key = name.casefold()
            if key not in existing_pers:
                names.setdefault(key, name)

            if len(names) >= BATCH_SIZE:
            # Larger batch, if over send to bulk_create
                flush_names(existing_pers, names, used_slugs)

        # already_there = _person_ids(Person)  # people from an earlier run, does not create them twice 
        # used_slugs = set(Person.objects.values_list("slug", flat=True))
    flush_names(existing_pers, names, used_slugs) # any remaining

    people = Person.objects.count() # printing out the count existing
    print(f"-- Populating Person's model done!\n- Person: {people}")
    _log_memory("Migration finished.")

    return people
