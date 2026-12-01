'''
here will lay the code to get or create person listed on tmdb_api call
Shared parts betweem create_movies and create_series

Everything about people(Person) lives here so create_movies / create_series / update
commands all share the same logic.


The current data  (after doing a )has mostly Director in general for Movies.
What if a person in a movie incoming is actually listed Co-Director ?
do not create a new row, Update the value, only between Director/co/First assistant
and for Producer/co/executive.
A person can be director and a writer and producer on the same media,
but would not be Director and First assistant direct... or Producer and co.

Does it change between a new Movie and an update?
So far update goes through all data again.


Create a list of pseudo-object that can be use for credit,
While storing all Person data, for the checking/creating person

Values desired per media type:
movie:  actor, director, writer
serie: creator
season: casting, producer
episode: guest_star, director, writer

'''
from dataclasses import dataclass
from typing import Any, Iterable
from collections import defaultdict
from devtools.services.data_cleaner_tools import clean_str
from devtools.services.extract_populate_media import unique_slug
from import_data.tools.set_people import process_candidates_to_people
from import_data.services.set_credits import sync_credits

from media_library.models import MediaCredit, SeasonCredit, EpisodeCredit, Job
from person.models import Person


CHARACTER_MAX_LENGTH = 255  # BaseCredit.character_name max_length
CAST_LIMIT: int = 20 # limit at 20 members for Cast
GUEST_STARS_LIMIT: int = 10 # limit at 20 members for Guest_stars

CREDIT_ROLE_LIMITS: dict = {
    "Creator": 4,
    "Co-Director": 3,
    "Co-Producer": 3,
    "Director": 4,
    "Executive Producer": 3,
    "First Assistant Director": 1,
    "Producer": 4,
    "Writer": 4,
    # "Screenplay": include itself in Writer
}

SCREENPLAY = ("Screenplay", "Writing")
DEPARTMENT = ('Directing', 'Writing', 'Production')


EPISODE_JOBS = {Job.JobType.DIRECTOR, Job.JobType.WRITER}  # episodes only keep these 2
SEASON_JOBS = {Job.JobType.PRODUCER, Job.JobType.WRITER}  # episodes only keep these 2
CREW_JOB_ALIASES: dict[str, tuple[str, str]] = {
    "director": (Job.JobType.DIRECTOR, "Directing"),
    "co-director": (Job.JobType.CO_DIRECTOR, "Directing"),
    "first assistant director": (Job.JobType.FIRST_ASSIST_DIRECTOR, "Directing"),
    "writer": (Job.JobType.WRITER, "Writing"),
    "screenplay": (Job.JobType.WRITER, "Writing"),
    "producer": (Job.JobType.PRODUCER, "Production"),
    "executive producer": (Job.JobType.EXECUTIVE_PRODUCER, "Production"),
    "co-producer": (Job.JobType.CO_PRODUCER, "Production"),
}

# build a pre made class that will encompass all data needed of a person to be saved later
# into Credit and Person.
@dataclass(frozen=True)
class CreditCandidate:
    """
    One person doing one job, as described by TMDB. Not saved anywhere yet. <br>
    Temporary Class to holds attribute for Person and Credits.
    """
    # person_id: int   # Should add the person'pk in here? same for slug once set?
    tmdb_id: int             # person's tmdb id
    name: str                # person's name
    job: str                 # Store the corresponding Job_id based on data
    character: str = ""      # only for Actor in Credit model
    photo_profiles: str = "" # "/abc.jpg" (TMDB), used later when creating the Person
    gender: int = 0          # TMDB values 0-3 match Person.Gender
    popularity: float | None = None # float value for Person


def load_existing_credits(obj: Any):
    '''
    ### Load/retrieve any existing Credit of a specific media. <br>
    obj expect object as Movie, Serie, Season, Episode. <br>
    it also fetches related objects 'job', 'person'.
    
    - credits work reverse for MediaCredit, SeasonCredit, Episode

    return list of existing credit and a tuple for the person (full_name, tmdb_id, pk) <br>
    Only works when media already exist. as it needs to do a look up query <br>
    else will return empty list [].
    '''
    print(f"load_exissting_credit()")
    qs = obj.credits.all().select_related('job', 'person')
    if qs:
        return list(qs)
    else:
        return []


def build_temp_creditcandidate(member: dict, job: str):
    ''' 
    Build a candidate from a TMDB cast/crew dict. None if id or name is missing. <br>
    Return a viable pending instance of the class <br>
    else return None
    - member: {}; expect a  member eg. cast, crew, guest_stars
    - job: what is 'job' type?
    '''  
    popularity = member.get("popularity", '')
    gender = member.get("gender")

    return CreditCandidate(
        tmdb_id=member["id"],
        name=member["name"],
        job=job,
        character=(clean_str((member.get("character") or "")[:255])), 
        gender=gender if gender in (0, 1, 2, 3) else 0,
        photo_profiles=member.get("profile_path") or "",
        popularity=popularity if isinstance(popularity, (int, float)) else None,
        # if no photo_profiles, popularity 
        # don't change the actual value on an existing instance (Maybe they already in the object)
    )


def apply_limit_crew(crew_candidates):
    '''
    crew members already selected per job roles. <br>
    here limit the amount being saved per job. <br>
    Will loop over the list given. <br>
    Keep at most `limits[job]` rows per job, first come first kept

    <br>
    Here might the place to peak, if a crew members was first set eg. as a co-director <br>
    But then new update shows them as Director, This would create a new instance <br>
    While it'S most likely, the job/credit of this person was actually updated. <br>
    Esp. if from the same job family. <br>
    Being a director and writer is ok, co-director and director less so. <br>
    if noticing Doublon like this do something.

    '''
    print(f"Set limit amount of crew being saved, only TOP ones.")
    limits = CREDIT_ROLE_LIMITS
    seen: set = set()  # (tmdb_id, job) pairs already kept
    counts: dict[str, int] = {}
    kept: list[CreditCandidate] = []

    for c in crew_candidates:
        if (c.tmdb_id, c.job) in seen: # Avoid doubling accident
            continue

        limit = limits.get(c.job)
        # c.job current is Director then limit set for Director eg.4
        if limit is not None and counts.get(c.job, 0) >= limit:
            continue

        seen.add((c.tmdb_id, c.job))
        counts[c.job] = counts.get(c.job, 0) + 1
        kept.append(c)

    return kept


def extract_cast(payload: dict) -> list:
    '''
    receive list of cast in dicts. Extract the top 18 <br>
    Then build potential new credits object. <br>
    - cast limits by itself. set at CAST_LIMIT

    ** Cast concern Movie, Season : casting comes from 'credit['cast']' **
    '''
    counter: int = 0
    candidates: list = []

    if not payload.get("cast"):
        return []

    # works for tmdb movie and seasons
    # sort() is stable, so equal/missing orders keep their original relative position
    cast = [m for m in (payload.get("cast") or []) if isinstance(m, dict)]
    cast.sort(key=lambda m: m["order"] if isinstance(m.get("order"), int) else 9999)

    # print(f"-- cast present: {cast}")
    for m in cast[:CAST_LIMIT]:
        if not (m.get("id") or not m.get("name")):
            # remove people with no name or no id.
            continue
        # Up to 20 Cast are kept max, with Name and ID.
        candidate = build_temp_creditcandidate(m, Job.JobType.ACTOR)

        if candidate:
            counter += 1
            candidates.append(candidate)

        if counter > CAST_LIMIT:
            break 
    return candidates


def extract_gueststars(payload: dict) -> list:
    '''
    receive list of cast in dicts. Extract the top 18 <br>
    Then build potential new credits object. <br>
    - it limits by itself. set at GUEST_STARS_LIMIT

    ** Cast concern Movie, Season : casting comes from 'credit['cast']' **
    '''
    # identical to extract_cast only change at payload.get("guest_stars") 
    # can dynamically work around that
    print(f"extract_gueststars()")
    counter: int = 0
    candidates: list = []

    if payload.get("guest_stars"):
        # sort() is stable, so equal/missing orders keep their original relative position
        cast = [m for m in (payload.get("guest_stars") or []) if isinstance(m, dict)]
        cast.sort(key=lambda m: m["order"] if isinstance(m.get("order"), int) else 9999)

        for i, m in enumerate(cast[:GUEST_STARS_LIMIT]):
            if not (m.get("id") or not m.get("name")):
                # remove people with no name or no id.
                continue
            candidate = build_temp_creditcandidate(m, Job.JobType.ACTOR)

            if candidate:
                counter += 1
                candidates.append(candidate)

            # Up to 20 Cast are kept max, with Name and ID.
            if counter > GUEST_STARS_LIMIT:
                break

        print(f" gueststar(s) added: {len(candidates)}")
        return candidates
    
    else:
        return [] # as None is not iterable and may throw error further down the script


def extract_crew(payload: dict, media_type) -> list:
    '''
    Default build: (media_id, person_id, job_id, '') <br>
    for crew members to be sent as potential candidates for Credit and as Person. <br>
    - extract the payload.get("crew") only for ["job"] value in Job.JobType

    ** crews concern Movie, Season : director, producer, writer comes from 'crew' **
    - Movie with the 3
    - Serie only with creator
    - Season for producer
    - Episode for Director, writer

    How to ensure season does not get director or serie gets writer?
    '''
    # initialize empty list, for future jsonfield reference ...
    candidates: list[CreditCandidate] = [] # hold Candidate objects
    
    for m in (payload or {}).get("crew", []):
        if not isinstance(m, dict):
            continue

        entry = CREW_JOB_ALIASES.get(str(m.get("job") or "").strip().lower())
        if entry is None:
            continue  # job we do not store

        job, expected_department = entry
        if (
            m.get("department") != expected_department
            or (media_type == "episode" and job not in EPISODE_JOBS)
            or (media_type == "season" and expected_department != "Production")
        ):
            continue  # right job name, wrong department: not the job we mean

        candidate = build_temp_creditcandidate(m, job)
        if candidate:
            candidates.append(candidate)
    return candidates


def extract_creator(data) -> list:
    '''
    Creator comes from some tvshow api.
    expected to receive data from TVShow <br>

    ** Creator concern Serie: creator comes from 'data['created_by']' only on Tv show api **
    '''
    candidates = [] # Pass on the new potential credit found

    if data.get("created_by"):
        print(f"getting the creator(s)")
        created_by = [creator for creator in data.get("created_by", [])]
        job = Job.JobType.CREATOR
        for m in created_by[:4]: # Limits at 4 Credit max
            candidate = build_temp_creditcandidate(m, job)
            if candidate:
                candidates.append(candidate)

        print(f"{len(candidates)} creator(s) found.")
        return candidates

    else:
        return []


def build_credit_candidates(data, media_type: str):
    '''
        Function will call different functions to extract viable people from the payload -> data:
    - Extract cast people from the payload -> data
    - Extract crew people (as Per job allowed)
    - Extract creator people 
    - Extract guest_stars people 
    
    The whole extraction in one call, with NO database access (easy to test):
        cast + (crew + creators, capped per job) + guest stars
    Returns the list of CreditCandidate = the 'pending_credits' of generate_temp_credit.
    - data: dict() data from payload
    - media_type: reference model type eg. movie, serie, season, episode...


    set caps limits on pending credit members <br>
    + at most one person per JobType family <br>
    '''
    pending: list[CreditCandidate] = [] # holds and return the candidates
    capped_crew_cred = []
    placeholder = None

    # data = data if isinstance(data, dict) else {} # used for all
    # extraction of theh data
    if media_type == 'episode':
        # a TMDB episode dict has 'crew' and 'guest_stars' at its TOP level
        data_credits = data
    else:
        data_credits = data.get('credits', {})

    # if not data_credits

    # 1 ---- extract cast and crew
    if media_type in ['movie','season']:
        # cast
        placeholder = extract_cast(data_credits)
        if placeholder:
            pending.extend(placeholder)
            print(f"Extracted cast members: {len(placeholder)}")
            placeholder.clear()
        else:
            print(f"No Cast??")

    if media_type in ['movie', 'season', 'episode']:
        # crew (director, writer, producer)
        placeholder = extract_crew(data_credits, media_type)
        if placeholder:
            print(f"all potential crew members extracted: {len(placeholder)}")
            # potential crew members need to be limited per jobs
            capped_crew_cred = apply_limit_crew(placeholder)
            pending.extend(capped_crew_cred)
            placeholder.clear()
            print(f"Top crew members kept: {len(capped_crew_cred)}")
            # got all potiental Crew members eg. directors, producer. need to limit import
        else:
            print(f"No crew??")
            
    if media_type == 'serie': # serie does not go to crews.only creator
        pending.extend(extract_creator(data))
    
    if media_type == 'episode':
        pending.extend(extract_gueststars(data))

    # Added to list of creditcandidate now they are limited per Job.
    # list potential candidates ready.
    print(f"-- List of potential candidates for credits Built. {len(pending)}")

    return pending



def set_credits_and_people(obj, media_type: str, tmdb_data: dict, created, job_names=None):
    """
    Create or update Credits corresponding to the `obj` received,
    allow to know which Model is being acted on <br>
    and extract the desired data to be store in their credits. <br>

    expected parameters:
    - obj: as object Movie, Serie, Season, Episode
    - media_type: str, as 'movie', 'serie', 'season', 'episode'
    - data: the data received from TMDB payload
    (as a whole, because different models takes different parts)
    - created: Bool, if media is new True, else if already exist False
    - job_names: Dict contains key:job.name , value:job.pk

    <br>

    Parent function who calls the main functions steps to
    select incoming credits, extracts candidate-people from it
    create/update Person instance, Check and set the credits.
    """

    result: dict[str, int] = {
        'tmdb_imported': 0,
        'db_existing': 0, # len(existing_credits),
        'unchanged': 0,
        'updated': 0,
        'created': 0,
        'deleted': 0
    }
    print(f"\n", "-"*50)
    print(f"set_credits_and_people()")

    # 1 - Will hold the potential credit temporarily with their Person attributes
    # Use to save Person and Corresponding credit fromt the media they were extracted from
    pending_credits = build_credit_candidates(tmdb_data, media_type)
    print(f"{len(pending_credits)} credits pending kept in total.")

    # print(f"\n", "-"*50)
    if not pending_credits or len(pending_credits) == 0:
        # What to do  if no credits // That's it
        print(f"it did not select any credit. no data available.")
        print(f"**Return nothing**")
        return {}

    # 2 ----- load credits if any existing -- Get the People associated 
    #             ONLY IF MEDIA IS UPDATING (created=false)
    # This should technically only work for Media that already exited. Therefore updated
    # If created=true, media is new, no credits can exist
    existing_credits = [] if created else load_existing_credits(obj) # 1 query or 3 query?
    print(f"{len(existing_credits)} existing credits fetched.", "\n")
    result["db_existing"] = len(existing_credits)

    # 3 - use this function to process all related to update/create people
    # this will return people involed with accessible pks.
    print(f"\n", "-"*50)
    people, result_p = process_candidates_to_people(
        pending_credits, existing_credits
    )  # 6-7 queries

    print(f"\n", "-"*50)
    new_credits = sync_credits(
        obj, media_type, pending_credits, existing_credits, people, result, job_names=job_names
    )

    print(f"\n", "-"*50)
    print(f"\n\nresult log:\n- people: {result_p}\n- credits: {new_credits}\n")
    if new_credits['tmdb_imported'] != new_credits['updated'] + new_credits['created'] + new_credits['unchanged']:
        print(f"\n There is an issue with the results. Doesnt match")
        print(f"\n imported should be == to created+updated+unchanged")
        
    elif new_credits['db_existing'] != new_credits['updated'] + new_credits['unchanged'] + new_credits['deleted']:
        print(f"\n There is an issue with the results. Doesnt match")
        print(f"\n DB existing should be == to unchanged+deleted")
        
    return result_p



def clear_dict(dict: dict):
    '''loop over Dict keys and clear values.'''
    dict.fromkeys
    for k in dict:
        dict[k] = 0
    # return dict

def set_episodes_credits_and_people(list_episode: list, media_type: str, tmdb_data: dict, job_names=None):
    """
    Parent function who calls the main function steps to
    select incoming credits, extracts candidate-people from it
    create/update Person instance, Check and set the credits.
    takes parameters:
        - list_episode: list of Episode object (created or updated)
        - media_type: str
        - tmdb media data: dict containing each episode's data
        - created: bool   # This one not sure if used then
        -
    """
    print(f"\n", "-"*50)
    print(f"set_episodes_credits_and_people()")

    result_c: dict = {
        'tmdb_imported': 0,
        'db_existing': 0,
        'unchanged': 0,
        'updated': 0,
        'created': 0,
        'deleted': 0,
    }

    result_per_ep: dict[str, int] = {
        'tmdb_imported': 0,
        'db_existing': 0,
        'unchanged': 0,
        'updated': 0,
        'created': 0,
        'deleted': 0,
    }

    all_credits = []
    candidates_by_eps = {}
    for ep in list_episode:
        ep_data = tmdb_data.get(ep.episode_number)
        if not ep_data:
            continue # No data on this episode.
        # print(f"ep: {ep}")

        pending_credits = build_credit_candidates(ep_data, media_type)
        if pending_credits:
            candidates_by_eps[ep.pk] = pending_credits
            all_credits.extend(pending_credits)

    result_c["tmdb_imported"] = len(all_credits) # all imported tmdb credits (all eps)

    print(f"\n", "-"*50)
    if not all_credits:
        # What to do  if no credits // That's it
        print(
            f"it did not select any credit. no data available."
            f"for model:{media_type} "
            )
        print(f"**Return nothing for**")
        return 

    # 2 ----- load credits if any existing -- Get the People associated
    # This should technically only work for Media that already exited. Therefore updated
    exist_credits_by_eps = defaultdict(list)
    existing_credits = list(EpisodeCredit.objects.filter(
        episode_id__in=[e.pk for e in list_episode]
    ).select_related('job', 'person'))

    for ep_cred in existing_credits:
        # append credits into exist_credits_per_ps dictper Episode.pk as key
        exist_credits_by_eps[ep_cred.episode_id].append(ep_cred) # only throw warning cause of Pylance

    print(
        f"in all episodes (the season). how many:"
        f"\ntotal already existing credits  {len(existing_credits)}"
        f"\ntmdb imported potential credits {len(all_credits)}"
    )

    people_by_ep: dict = {}
    all_people = []
    # use this function to process all related to update/create people
    # this will return people involed with accessible pks.
    people, result_p = process_candidates_to_people(
        all_credits, list(existing_credits)
    )  # 6-7 queries

    print(f"\n", "-"*50)
    # set credits per episodes
    for ep in list_episode:
        clear_dict(result_per_ep) # reset the values
        result_per_ep["db_existing"] = len(exist_credits_by_eps.get(ep.pk, []))
        pending = candidates_by_eps.get(ep.pk, '')
        if not pending:
            print(f"No credit found for this episode")
            continue
        # send
        new_credits = sync_credits(
            ep,
            media_type,
            pending,
            exist_credits_by_eps.get(ep.pk, []),
            people,
            result_per_ep,
            job_names=job_names,
        )
        if (
            new_credits["tmdb_imported"]
            != new_credits["updated"]
            + new_credits["created"]
            + new_credits["unchanged"]
            # - new_credits["deleted"]
        ):
            print(f"\n**There is an issue with the results on this ep: {ep}.**")
            print(f"\n'imported' should be = to created + updated + unchanged.")

        elif (
            new_credits["db_existing"]
            != new_credits["updated"]
            + new_credits["unchanged"]
            + new_credits["deleted"]
        ):
            print(
                f"\n**There is an issue with the results  on this ep: {ep}**."
                f"\nDoesnt match."
                f"\n'DB existing' should be == to unchanged + deleted + updated."
                )

        elif (
            new_credits["db_existing"]
            != new_credits["tmdb_imported"] + new_credits["deleted"]
        ):
            print(f"\n**There is an issue with the results on this ep: {ep}**."
                f"\nDoesnt match."
                f"\n'DB existing' should be == to tmdb_imported + deleted."
                )

        else:
            print(f"Result new credit import matches!!")
        print(f"credit result for ep: {ep}:\n{new_credits}")
        # adding up log results
        for i in result_c:
            if i in ['db_existing', 'tmdb_imported']:
                pass
            else:
                # print(f"Adding result ep log to: {i} - value: {new_credits[i]}")
                result_c[i] += new_credits[i] # 

    result_c["db_existing"] = len(existing_credits)
    print(f"\n", "-"*50)
    print(f"\nresult log:\n- people: {result_p}")
    print(f"- total result credits: {result_c}")

    print(f"\n", "-"*50)
    return result_p
