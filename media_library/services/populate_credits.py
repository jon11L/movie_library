# import time

from devtools.services.extract_populate_media import get_sources, bulk_create, check_character, get_person_ids
from media_library.models import Job

from devtools.services.debug_helper import _log_memory

"""
- Populate all Credits:
loop over the different Media (Movie, season etc..)
for each media's row for each field find the Person's involved with their job
and append it to a list to bulk Create the corresponding credit.
eg: for obj in Movie:
        director = [d for d in obj.director]        

        
- Reversing Migrations! TO NOT USE!!
loop over all the model listed and delete their rows.
connect to db via django.db connection
reset all Ids to 1.
BECAREFUL!
reversing the migration entirely deletes any data/rows of models listed in models_to_clear[]


WHAT MOVES WHERE
    Legacy field                              ->  New row                 Job
    ----------------------------------------      ---------------   -----------------
    Movie.director   ["Jason Friedberg", ...]     MediaCredit         Director
    Movie.writer     ["Lance Khazei", ...]        MediaCredit         Writer
    Movie.casting    [{"name", "role"}, ...]      MediaCredit         Actor
    Serie.created_by ["Jaroslav Petřík", ...]     MediaCredit         Creator
    Season.casting   [{"name", "role"}, ...]      SeasonCredit        Actor
    Season.producer  [{"job", "name"}, ...]       SeasonCredit        Producer, Executive Producer, Co-Producer
    Episode.director ["Ralph Hemecker", ...]      EpisodeCredit       Director
    Episode.writer   ["Glen Morgan", ...]         EpisodeCredit       Writer
    Episode.guest_star [{"name", "role"}, ...]    EpisodeCredit       Actor


  * Season.producer holds many kinds of jobs (Casting, Production Supervisor, ...).
    Only the ones in SEASON_CREW_JOBS are kept. The rest stay in the legacy field,
    and come back from TMDB if you whitelist them later and re-import.
  * Re-running is safe for the same reason (nothing is created twice).

"""

# ================================== 2. the trigger  ===============================
def create_credits():
    print(f"Populating Credits models")
    """-- STEP 3. Create the credits. Every Person and Job already exists at this point."""
    # Person = apps.get_model("person", "Person")
    # Job = apps.get_model("media_library", "Job")
 
    # bulk_create cannot hand back the ids on every database, so we look them up by name.
    person_id = get_person_ids()
    job_id = dict(Job.objects.values_list("name", "pk"))

    if not person_id or not job_id:
        print(f"Person or Job is not reachable or does not have any data")
        return

    # Pass: one legacy table at a time, each filling its own credit table.
    total_credit = 0
    for rows, Credit, parent_column in get_sources():
        _log_memory(f"...")
        # Credit = apps.get_model("media_library", credit_model) # eg. credit-model as SeasonCredit model 
        # Credit = Credit.objects.all() # eg. credit-model as SeasonCredit model 
        credits = (
            Credit(
                **{parent_column: parent}, #eg. media_id: pk  // season_id: pk
                person_id=person_id[name.casefold()], # pk of the person
                job_id=job_id[job], # Jobtype: Director, Writer etc...
                character_name=check_character(role), # Will be empty string if not Actor
            )
            for parent, job, name, role in rows()
        )

        # total_credits = len(credits)
        # ignore_conflicts=True: if the unique constraint says "this credit
        # already exists" (duplicate in the data, or a re-run), skip it silently.
        bulk_create(Credit, credits, ignore_conflicts=True)  # duplicates are skipped
        count_credit = Credit.objects.count()
        print(f"-- Total credit {count_credit} created\n")
    _log_memory(f"Finished -- in total '{count_credit}' credit were created.")
    _log_memory(f"Migration finished.")
