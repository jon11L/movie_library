"""
WHAT HAPPENS TO EACH CREDIT
    in TMDB, not in DB                       -> created   (1 bulk_create)
    in both, job or character differ         -> updated   (1 bulk_update)
    in both, identical                       -> untouched
    in DB, not in TMDB (old structure)       -> DELETED   (1 delete)
    - Guard: if TMDB sent NO candidates at all (failed or empty response) nothing is
      deleted, so a bad API answer can never wipe the credits of a media.

THE METHOD: "peel off" what is already settled, until only the real work is left.

    wanted   = the credits we want (built from the TMDB candidates)
    existing = the credits already in the DB for this media

    PASS 1  identical credit in both (same person, job, character)
              -> do nothing. Remove it from BOTH lists.
    PASS 2  what is left: same person, same SLOT (see below), different job/character
              -> update the existing credit in place. Remove it from BOTH lists.
    PASS 3  what is left in `wanted`    -> create
            what is left in `existing`  -> delete, BUT ONLY if TMDB sent something for
                                           that same group of jobs (the guard)
"""

from media_library.models import Job

from devtools.services.extract_populate_media import unique_slug, check_character
from media_library.models import MediaCredit, SeasonCredit, EpisodeCredit
from media_library.tools.get_jobs import get_jobs_name_pk_dict

# JobType = Job.JobType

credit_model_map = {
    'movie': (MediaCredit, 'media_id'),
    'serie': (MediaCredit, 'media_id'),
    'season': (SeasonCredit, 'season_id'),
    'episode': (EpisodeCredit, 'episode_id'),
}

# job_names_cached: dict[str, int] = {}

# def get_jobs_name_pk()  -> dict[str, int]:
#     """ 
#     create a dict of all job names with their Pks. <br>
#     - Cache it with a dict for the whole import.
#     - update 'job_names_cached' if empty. 
#     - would be only 1 query total, instead of 1 per media obj.
#     """
#     # Does jobs exist?
#     jobs = dict(Job.objects.all().values_list('name', 'pk'))
#     if not job_names_cached:
#         job_names_cached.update(dict(Job.objects.all().values_list('name', 'pk')))
#         print(f"job names not cached. Caching them\n")
#     else:
#         print(f"job names cached.\n")
#     # return dict(Job.objects.all().values_list('name', 'pk'))
#     return job_names_cached


def _wanted_character(job_name: str, character: str) -> str:
    """Only actors have a character name (BaseCredit.clean says the same)."""
    return character if job_name == Job.JobType.ACTOR else ""


def build_credits(obj, media_type: str, jobs: dict, pending_credit, person_id: dict):
    '''
    Takes the needed data, build a viable credits instance. <br>
    appends them to a list and returns this list. <br>

    - obj: the saved Movie / Serie / Season / Episode (we need obj.pk)
    - jobs: {job name: job pk}
    - pending_credit: the CreditCandidate list
    - person_id: {tmdb_id: person.pk} from process_candidates_to_people()
    '''
    print(f"Building credit instances")
    # unpack tuple value from media_type key
    cred_model, media_id = credit_model_map[media_type] # unpack tuple
    credits_list = []
    print(f"-- Credit on instance: {media_id}")
    # set fields into credit.
    for i, c in enumerate(pending_credit):
        pk = person_id[c.tmdb_id] # associate the credit instance with person.pk via tmdb_id link
        c_job = jobs[c.job]

        if pk:
            # use this system to be dynamic between Models (eg. Movie-MediaCredit, Season-SeasonCredit)
            credits_list.append(cred_model(**{
                media_id: obj.pk,
                "person_id":pk,
                "job_id":c_job,
                "character_name":check_character(c.character) if c.character else "",
            }))

    print(f"pending credits built count: {len(credits_list)}")
    return credits_list


def bulk_update_credits(credit_list, media_type):
    """
    Bulk_update the existing credits (only job and character can change).
    Each credit is a real instance loaded from the DB, so it carries its pk and
    bulk_update knows which row to change.
    """
    print(f"About to bulk_update.")
    cred_model, media_id = credit_model_map[media_type] # unpack tuple
    print(f"Credit Model receiving new row updates: {cred_model}")
    if not credit_list:
        return 0
    # credit_model = type(credit_list[0]) # recognize which model it is on.
    return cred_model.objects.bulk_update(credit_list, ["person", "job", "character_name"])


def bulk__create_credits(credit_list: list, media_type):
    """
    Bulk_create the new  credits from credit_list.
    - credit_list: Hold the credits instances
    """
    cred_model, media_id = credit_model_map[media_type] # unpack tuple

    if not credit_list:
        return 0
    print(f"the credit model receiving new rows: {cred_model}")
    # maybe import the obj and use obj.credits.set() on it, less query?
    # ["media_id", "person_id", "job_id", "character_name"])
    return cred_model.objects.bulk_create(credit_list) 


def delete_credits(orphan_list) -> int:
    """Takes the remaining leftover unclaimed credits and deletes them"""
    if not orphan_list:
        return 0
    model = type(orphan_list[0])
    print(model)
    deleted, _ = model.objects.filter(pk__in=[c.pk for c in orphan_list]).delete()
    return deleted


def set_credits(wanted: list, obsolete, result, media_type) -> dict:
    """
    Apply the changes on credits: <br>
    then update, then create, delete, (1 query each). <br>
    - **wanted**: represent extra credits not existing in DB - Create
    - **obsolete**: represent extra DB credits no longer in newer data set - Delete
    - **result**: Dict storing key result to log.
    - **media_type**: Model type eg. 'movie' 'season'...
    """
    to_create, to_update, to_delete = None, None, None
    created = 0

    if not wanted or not obsolete:
        print(f"Skip Swipe_update as there isn't extra credits or obsolete ones.")
    to_create, to_delete, to_update = swipe_update(wanted, obsolete)

    if to_update:
        updated = bulk_update_credits(to_update, media_type)
        # result['updated'] = 0
        if updated:
            result['updated'] = updated
            print(f"updated: {updated}")

    if to_create:
        print(f"to_create: {len(to_create)}")
        created = bulk__create_credits(to_create, media_type)
        # result['created'] = 0
        if created:
            # len_created = len(created) # might throw error ?
            result['created'] = len(created)
            print(f"{result['created']} credits created confirmed!")
        else:
            print(f"Bug at bulk creation")

    if to_delete:
        print(f"\nleft_over/ to delete: '{len(to_delete)}'")
        # result['deleted'] = 0
        deleted = delete_credits(to_delete)
        if deleted:
            result['deleted'] = deleted
        print(f"deleted: '{deleted}'")

    return result


def check_credits(tmdb_credits: list, existing_credits) -> tuple[list, list, int]:
    """
    Check if new build credits are already present in the Db if so stays the same, do nothing. <br>
    Compare the wanted credits with the existing ones, in 3 passes.

    - tmdb_credits: unsaved credit instances from build_credit
    - existing_credit: credits loaded from the DB (job and person are loaded with them)
    - job_name_of: {job pk: job name}, to know the slot of a credit from its job_id

    <hr><br>
    PHASE 1  identical (person, job, character)  -> untouched <br>
    
    Returns (to_create, to_update, unchanged).
    """
    existing_credits = list(existing_credits)
    # ---------- PASS 1: identical credits ----------
    # The unique constraint (media, person, job, character_name) guarantees that no two
    # existing credits share this key, so a dict is safe.
    existing_by_key = {
        (c.person_id, c.job_id, c.character_name): c for c in existing_credits
    }
    still_wanted: list = []
    unchanged = 0

    # Check in TMdb credits which one are already set correctly in existing, and which to create
    for w in tmdb_credits:
        key = (w.person_id, w.job_id, w.character_name)
        # means they are identical, nothing to do.
        if existing_by_key.pop(key, None) is not None:
            unchanged += 1               # exists already, nothing to do
        else:
            still_wanted.append(w) # the new credits

    # whatever is still in existing_by_key was not matched exactly 
    # or not part of new structure
    print(f"{unchanged} credit(s) were already existing and stay as is.")
    print(f"{len(still_wanted)} wanted credit(s) to be created.")
    leftover_existing_db = list(existing_by_key.values()) # keep remaining orphans episode
    print(f"{len(leftover_existing_db)} credit(s) from DB are left unclaimed.. \n")

    return still_wanted, leftover_existing_db, unchanged


def swipe_update(new_credits: list, obsolete: list):
    """
    Take the obsoletes credits and remaining new one.
    if both of them present.
    Then use put the new credit attr values into the obsolete and update them.
    return whatever is still wanted and the updated ones.
    - new_credits: list of newly built credit not set. (not created)
    - obsolete: list of old credits not present in the new selected import
    """
    swap_update = [] # use obsolete credit to update new one it instead of delete/create
    old_credits_i = {}
    new_credits_i = {}
    count_match_key = 0 # to print in the end the result, how many were actually update
    count_match_index = 0
    # if a job change, does not matter, if the person existed as a different job before
    # the new one will come and the existing become obsolete, they will then update themselve
    # There maybe give a priority with certain shared attribute. 1st: person, 2nd:job 3:character
    # If charater name changes?
    # check by key {(person, job=actor): credit}
    new_by_pers_job_key = {}
    if not new_credits or not obsolete:
        print(f"No update to perform, as no 'obsolete' and 'new' to sync together.")
        return new_credits, obsolete, swap_update

    # fetch the obsolete object
    # create a dict key:index, value:object for each old and new.
    # then loop over one if i index key in the other get the value
    # Only do on MediaCredit and SeasonCRedit, because episode will come with all their eps at once.
    print(f"- The obsolete/leftover list for now: {len(obsolete)}")
    print(f"- {len(new_credits)} new credit to check.")
    # create a dict with key:index on list,  value: the item itself
    for i, o in enumerate(obsolete):
        old_credits_i.setdefault(i, o)
    for i, n in enumerate(new_credits):
        k = (n.person_id, n.job_id) # that's the key to get the credit element
        new_by_pers_job_key.setdefault(k, n)

    # now loop over old credit
    # and with custom key update their value from new pending credits.
    print(f"Match obsolete/new credit by key person/job:")
    for i, j in old_credits_i.items():
        if len(new_credits) == 0 or not new_credits:
            print(f"Done. No more new credits to use on old ones.")
            break
        if len(obsolete) == 0 or not obsolete:
            print(f"Done. No more obsolete credits to use for new ones.")
            break

        # if this key means only character_name changed.
        key = (j.person_id, j.job_id) #checking these values against new credit for key match
        # print(f"key construct for match: {key}")
        key_match = new_by_pers_job_key.get(key, '')
        # print(f" old credit reference: {j}")
        # print(f"key match is: {key_match} ")
        if key_match:
            count_match_key += 1
            # only the character name is to change.
            # remove from old and new credit. put into update
            print(f"key match found: {key}")
            # print(f"- between: {j} \nand: {key_match}")
            j.character_name = key_match.character_name            
            swap_update.append(j) # append the credit instance to this list for update after
            new_credits.remove(key_match) # remove the element from the list, so it does not go in bulk create
            obsolete.remove(j) # same as above with delete

    # if still obsolete and new_credit, update the old credit with the new
    # just swipe and pair by index
    # put into update, remove from both and new list
    old_credits_i = {} # Re set the old credit checkup.
    for i, o in enumerate(obsolete): # index, object
        old_credits_i.setdefault(i, o)
    for i, n in enumerate(new_credits):
        new_credits_i.setdefault(i, n)

    # now loop over old credit again
    # and with index key, update their value from new pending credits.
    # maybe later can add also a key person only test
    for i, j in old_credits_i.items():
        if len(new_credits) == 0 or not new_credits:
            print(f"Done. No more new credits to use on old ones.")
            break
        if len(obsolete) == 0 or not obsolete: # maybe not necessary? but if wrapp in func anyway
            print(f"Done. No more obsolete credits to use for new ones.")
            break

        new_c = new_credits_i.get(i, '') #

        if new_c:
            # place values of new credit into the old existing credit
            j.person_id = new_c.person_id
            j.job_id = new_c.job_id
            j.character_name = new_c.character_name
            # print(j)
            swap_update.append(j) 
            new_credits.remove(new_c)
            obsolete.remove(j)
            count_match_index += 1
            # print(new_c)

    print(
        f"{count_match_key} match paired by key person tmdb_id(Technically an update)"
        f"\n{count_match_index} match paired by key index."
        f"\nSUM: To update: {len(swap_update)} --"
        f"to create: '{len(new_credits)}' -- num to delete: '{len(obsolete)}'"
        )
    # print(f"-- to create:{new_credits}\n-- delete:{obsolete} ")
    # remaining to create, to delete, and the one to update
    return new_credits, obsolete, swap_update



def sync_credits(
    obj,
    media_type: str,
    pending_credit: list,
    existing_credits: list,
    people: dict[int, int],
    result: dict[str, int],
    job_names=None,
):
    """
    Bring the credits of `obj` in line with TMDB.
    - obj: the saved Movie / Serie / Season / Episode
    - media_type: 'movie', 'serie', 'season', 'episode'
    - pending_credit: CreditCandidate list (from build_credit_candidates)
    - existing_credit: credits already in the DB (from load_existing_credit), [] if new
    - people: {tmdb_id: person.pk} (from process_candidates_to_people)
    - job_names: Dict contains key:job.name , value:job.pk
    - result: Dict to store and log results and print in the end.

    save a credit for a Media. <br>
    Need: (media_id, person_id, job_id, character) <br>

    - call get_jobs_name_pk to get all Job name allowed <br>

    Manage to save on models dymamically, for: <br>
    MediaCredit, SeasonCredit and EpisodeCredit <br>
    as it uses reverse accessor attributes directly from the parent model object <br>

    pending_credits hold the newly imported viable Person and credit <br>
    (
    person_id, person_name, job,, character person_gender, <br>
    person_photo_profiles, person_popularity
    )
    It then update existing credit, <br>
    update the corresponding people and create newpeople if needed <br>
    """
    print(f"sync_credits()")
    # - if any stray_db_credit can they be used to be updated with one that supposed to be created?
    # If incoming credit is 0 or None, abort probably an issue in data, cancel the import
    if not pending_credit:
        print(f"An issue, no credit coming in..?")
        result['unchanged'] = len(existing_credits)
        return result

    if job_names is None: # the dict passed was empty or not passed.
        print(f"Job name not set -- setting them-")
        job_names = get_jobs_name_pk_dict()  
    else:
        print(f"Job name set!!")


    # need to set only one job per family job for one peron
    print(f"\nAssembling and creating the credits instances now for: {media_type} - '{obj}'.")
    credit_list = [] # initialize list to hold Credits instances to be saved/updated.
    # jobs = get_jobs_name_pk() # 1+ query

    # should be creating Credits instance dynamic to the model.
    credit_list = build_credits(obj, media_type, job_names, pending_credit, people)
    result['tmdb_imported'] = len(credit_list)

    wanted, obsolete, unchanged = check_credits(credit_list, existing_credits)
    result['unchanged'] = unchanged

    final_result = set_credits(wanted, obsolete, result, media_type)
    return final_result
