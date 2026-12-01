"""

set_people.py - everything about PEOPLE during a TMDB import.
This file contains functions related to processing and managing Person instances during a TMDB import.
Functions include:
- _fill_blanks: Completes a legacy Person with TMDB data without overwriting existing

"""
from typing import Any, Iterable

from django.utils import timezone

from devtools.services.data_cleaner_tools import clean_str
from devtools.services.extract_populate_media import unique_slug, check_character

from person.models import Person


# field on Person
# gender = m.get("gender")
# popularity = m.get("popularity")
# profile_images = member.get("profile_path") or ""
# bio = f"{biography}"  # for Bio in str text, some \n are used. How are they tranformed once stored.


# def _fill_blanks(person: Person, cand: CreditCandidate) -> None:
def fill_fields(person: Person, cand) -> None:
    """Update on an existing person with TMDB data. don't overwrite some fields once set."""
    person.tmdb_id = cand.tmdb_id

    if not person.profile_images and cand.photo_profiles:
        person.profile_images = [cand.photo_profiles]
    if not person.gender and cand.gender:
        person.gender = cand.gender
    if person.popularity is None and cand.popularity is not None:
        person.popularity = cand.popularity

    person.updated_at = timezone.now()


def _new_person(candidate) -> Person:
    """
    Unmatched candidates. Build a person object
    bulk_create skips save()
    Need to do a post_save function at the end
    """

    # base = unique_slug(cand.name, used_slugs)[:200] or "person"
    return Person(
        tmdb_id=candidate.tmdb_id,
        full_name=check_character(candidate.name),
        # slug=f"{base}-{cand.tmdb_id}", # to correct
        profile_images=[candidate.photo_profiles] if candidate.photo_profiles else [],
        gender=candidate.gender if candidate.gender in Person.Gender.values else 0,
        popularity=candidate.popularity,
    )


def build_new_people(candidates: list[Person]):
    '''
    Here build the person instance from the list of object received. <br>
    '''
    new_people =[]
    for c in candidates:
        temp = _new_person(c)
        new_people.append(temp)

    return new_people


def build_existing_people(exist_people, pending_candidate: Iterable)  -> list:
    '''
    - Update people in the existing credits. 
    - Takes a list, extract all names
    - Update them based on Candidate
    need to pass 
    '''
    # i need a dict with candidate.tmdb_id as key and person.pk as value
    print(f"-- updating the existing people")
    people_update_list = []

    for p in pending_candidate:
        # if p.name in exist_people['name']: # checks correctly in the list of dict ?
        if p.name in [e_p['name'] for e_p in exist_people]: # checks correctly in the list of dict ?
            people_update_list.append(
                # Person must actually be the queryset fetch earlier
                Person(
                    # must get the Pk to be able to update right instance
                    # id: int   # Should add the person'pk in here? same for slug once set?
                    tmdb_id = p.tmdb_id,
                    # full_name =  p.full_name, # not needed as if Person exist, name already set and dont need change       
                    profile_images = p.photo_profiles,
                    gender = p.gender,
                    popularity = p.popularity
                )
            )

    return people_update_list


def update_existing_people(people_update_list):
    '''
    Here does a bulk update on People without Tmdb_id <br>
    - people_update_list: iterable of Person instances <br>
    '''
    num = Person.objects.bulk_update(
        people_update_list, ["tmdb_id", "profile_images", "gender", "popularity", 'slug']
    )
    return num


def bulk_create_people(people_update_list):
    '''
    Here does a bulk update on People without Tmdb_id <br>
    - people_update_list: iterable of Person instances <br>
    '''
    new_people = Person.objects.bulk_create(people_update_list,  ignore_conflicts=True)
    return new_people



# Create a set of tuples with each person (tmdb_id, full_member)
def set_unique_candidates(candidates: Iterable) -> dict[int, Any]:
    '''
    Create a dict with each candidate (tmdb_id as key and Candidate Instance as value) <br>
    that were selected in the data, keeps only one person if appearing several times <br>

    return a dict with with unique tmdb_id:
    - key: tmdb_id
    - value: the creditcandidate
    '''
    print(f" Set candidates as dict of 'p.tmdb_id: p' ")
    candidates_ids: dict[int, Any] = {}
    for c in candidates:
        candidates_ids.setdefault(c.tmdb_id, c)

    # print(f" all candidates {candidates_ids}\n")
    print(
        f"- all potential candidates person found: {len(candidates_ids)}", 
        # f"\nthe 2 first one: {[j for i, j in enumerate(candidates_ids, start=1) if i <=2 ]}"
        )

    return candidates_ids



# def candidate_in_db(c_list, people):
#     ''' 
#     (Credits not existing, no update. 
#     that it is in creating new credit and assiociating person) <br>

#     Check if the selected people from data exist in the DB. <br>
#     - c_list: potential candidate from payload data (Coming credits[] -> cast{} ...)
#     - people: existing people/Person in DB
#     Separate people existing already in DB and the ones that don't
#     '''
#     # Working on it
#     p_list = []
#     credits_people_in = set() # keep people unique
#     credits_people_out = set()
#     tmdb_people_id = [cand.tmdb_id for cand in c_list]

#     tmdb_people_name = [cand.name for cand in c_list if cand.tmdb_id not in tmdb_people_id]

#     credits_people_in.add(people.filter(tmdb_id__in=tmdb_people_id))
#     credits_people_in.add(people.filter(full_name__in=tmdb_people_name))

#     for cand in c_list:
#         p_list.append((cand.tmdb_id, cand.name))

#     return None, None


def get_exist_credit_people(known_credits) -> dict[str, Person]:
    ''' 
    Takes the list of exisiting credits and return a dict: <br>
    - s.person.full_name: s.person, <br>

    '''
    seen = set() # get pks to keep unique
    existing_people: dict[str, Person] = {}

    for c in known_credits:
        if c.person.pk not in seen and c.person.tmdb_id is None: 
            # at first most all will have no tmdb
            # the outer function knows to update these instances, because no tmdb_id
            # get the tmdb_id as the key and the person object as the value
            existing_people.setdefault(c.person.full_name, c.person) # if they dont have tmdb id then what
            seen.add(c.person.pk) # Keep people unique in existing_people

    print(
        f"{len(existing_people)} "
        f"People found/fetched by field name from already existing credits."
        )
    
    return existing_people
    # check = [
    #     {"name": s.person.full_name, "tmdb_id": s.person.tmdb_id, "obj": s.person}
    #     for s in known_credits
    # ]

    # this should be a set to ensure uniqueness
    # return check


    # legacy: dict[str, Person] = {}
    # for credit in known_credits:
        # if credit.person.tmdb_id is None:
            # legacy.setdefault(credit.person.full_name, credit.person)
    # return legacy



def get_people_by_tmdb_id(candidates_tmdb: dict[int, Any]):
    """
    - candidates_tmdb: dict of tmdb keys
    filters through Person with tmdb_id field against list of candidates' tmdbid <br>
    values_list gives (tmdb_id, pk) pairs, dict() turns them into {tmdb_id: pk}. <br>
    This dict is what we hand back at the end: "keep the pks for later". <br>
    It looks for existing people based on candidates tmdb_id. <br> 
    """

    # Here will be better to append all episode together so it loads all at once
    people_tmdb: dict[int, int] = dict(
        Person.objects.filter(tmdb_id__in=list(candidates_tmdb)).values_list("tmdb_id", "pk")
    )

    print(
        f"{len(people_tmdb)} "
        f"People in DB found from the candidates list with Tmdb_id."
        )
    
    return people_tmdb



def get_people_by_name(candidates_tmdb: list):
    """
    - candidates_tmdb: dict of keys 'name', values 'pk'

    values_list gives (tmdb_id, pk) pairs, dict() turns them into {tmdb_id: pk}. <br>
    This dict is what we hand back at the end: "keep the pks for later". <br>
    It looks for existing people based on candidates tmdb_id. <br> 
    """
    # remove the one who already have tmdb_ids
    people_name_pk: dict[str, Person] = {}
    name_candidates = [j.name for j in candidates_tmdb]
    # the one with tmdb_id already fetched before. Avoid reinserting possibly same person.
    pers = Person.objects.filter(
        tmdb_id__isnull=True, full_name__in=name_candidates
    )

    for p in pers:
        people_name_pk.setdefault(p.full_name, p)
        

    print(
        f"- {len(people_name_pk)} "
        f"People in DB found from the candidates list with name."
        )
    return people_name_pk



# Main runner function
def process_candidates_to_people(pending_candidates: Iterable, existing_credit: list):
    '''
    Solve the candidates to Person's instance <br>
    - pending_candidates: all the potential candidates (people)

                    HOW TO PROCEED:
    - 1. create a dict of candidate_tmdb, candidate for tmbd_id lookup
    <br>
    - 2. find all people existing from the candidates:
        - 1.a First with tmdb_id (no update needed) -> Nothing
        - 1.b if existing credit - look up the credit with name -> Bulk_update
        - 1.c last, with name on all DB (update needed) -> Bulk_update
    <br>
    - 3. remaining candidates doesnt exist in DB, create them 
        - -> Bulk_create
    <br>
    - 4. left over people: <br> 
    (found in existing credits but not in new imported one, 
    will be dealt only in removing their credits after)
    <br>
    - 5 send back the dict of {tmdb_id, person.pk} 

    Two candidates with the same name (two different "John Smith" in one cast) are
    AMBIGUOUS: a name cannot tell us which one a legacy person is. We never claim
    response: assuming their tmdb_id is different therefore diff people
    if not find by tmdb_id, but 1 found by name, set the first one to this person 
    (it does not have a tmdb that seals it).
    then the 2nd person gets created.

    <hr>
    
    loop over the pending_credits with .name and .tmdb_id to check if candidate in existing_credit.people
    Keep only one a person with their_tmdb_id and name, in  a set to ensure uniqueness, set of tuple
    for the person found based on their attribue
    if found with tmdb_id. Then person correctly set. append for Bulkupdate with extra value
    create a Set (ensure uniqueness) for the person in there (add their, pk and all attributes) -> Bulk_update on Person
        For the one not in existing_credit_people in a separate list. 
    check again against all people to see if they exist, if so Bulk_update if not bulk_create
    
    --------------------------------------------------------
    At some point there will be an existing movie with existing Actors, candidates <br>
    set in the credits. with tmdb_id set. this can be another person with the same name, <br>
    that was given a tmdbid earlier from another import. <br>
    It was set at first, because of keeping the names unique. <br>
    if finding a candidate with name = to one in the existing credit we set tmdb_id
    but if already set, we create a new person <br>
    (Otherwise it will not solve the pb, only transfer the whole identity to the new person with same name)
    once tmbd_id is set problem shouldn't occur further
    '''
    result = {
        'tmdb_imported': 0,
        'db_existing': 0,
        'updated': 0,
        'unchanged': 0,
        'created': 0,
        'extra/notincredit': 0
    }
    # claimed: Person.pk -> Person INSTANCE. bulk_update needs real instances loaded
    # from the DB, because it uses each instance's pk to know which row to update.
    claimed: dict[int, Person] = {}
    existing_credit_people: dict = {}
    # compare incoming credits to existing credits. Any remaining gets deleted.
    process_people = {} # remove as people get updated or created to keep track.
    
    # 1- get a dict with all unique candidates (candidate.tmdb_id, candidate instance)
    # They must all be either found or created. no query
    candidate_tmdb_ids = set_unique_candidates(pending_candidates)
    if candidate_tmdb_ids == 0 or candidate_tmdb_ids == None:
        print(f"No candidates at all! No credits? Return")
        return {}, result # empty no candidates, nothing to fetch


    result['tmdb_imported'] = len(candidate_tmdb_ids)

    # 2- look up for any existing person from the pending candidates list with tmdb_id
    # They need no updates.     1 query
    print(
        f" -- 1st Option. Look up any existing people with the tmdb_id field"
        f" from the data candidates."
        )
    
    # gives dict of key: values -> "tmdb_id": "pk"
    people_with_tmdb_id = get_people_by_tmdb_id(candidate_tmdb_ids) # 1 query
    # we append to it later person that are updated/created and tmdb set.
    result['unchanged'] = len(people_with_tmdb_id)


    def candidates_remaining():
        """
        candidates that have no person yet and whose name is not ambiguous <br>
        Return the list of full candidate instance remaning. <br>
        """
        # Check for every tmdb keys in candidate_tmdb_ids if found in list people_with_tmdb
        # if not: keeps the instance.
        remaining =  [
            c for tmdb, c in candidate_tmdb_ids.items()
            if tmdb not in people_with_tmdb_id # and name_count[_name_key(c.name)] == 1
        ]

        # print(f"*{len(remaining)} remaining candidates without people.*")
        return remaining

    # 3- Find / Link Candidates and People
    #  if existing credits look for candidate match with name
    remaining = candidates_remaining()
    print(f"{len(remaining)} remaining candidate to people not linked with tmdb_id ")

    # 2nd look up: By name if existing credits
    if existing_credit and remaining:
        # ONLY WORKS IF MEDIA exist and credits are with it
        # no query as already prefetched before
        print(" -- 2nd option. Some Credits exist in DB. ")
        print(f"We check the people from DB through the existing credits.")
        existing_credit_people = get_exist_credit_people(existing_credit)

        # for each candidate find and retrieve a person by name if in existing credits
        for c in remaining:
            # pop() = take it out of the dict: a legacy person can be claimed only ONCE
            person = existing_credit_people.pop(clean_str(c.name), None) # returns the person instance
            if person is None:
                continue
            fill_fields(person, c) # Set values on fields of Person
            claimed[person.pk] = person # generate a key: value pair in claimed.
            people_with_tmdb_id[c.tmdb_id] = person.pk
    elif remaining and not existing_credit:
        print(f" -- 2nd option. Not possible, no credits already existing. Or already all found")

    # 3rd look up. by Name in all DB
    remaining = candidates_remaining() # check how many are remaining
    if remaining:
        print(
            f"Still {len(remaining)} "
            f"remaining candidates to people // after checking through existing credits."
            " -- 3rd option."
            "-  We check if the people from tmdb-data exist in the DB by name only."
            )
        # print(remaining)
        # Then must find the remaining by name. they need update
        db_people_with_name = get_people_by_name(remaining)

        # for each candidate find and retrieve a person by name lookup in the DB
        for c in remaining:
            # pop() = take it out of the dict: a legacy person can be claimed only ONCE
            person = db_people_with_name.pop(clean_str(c.name), None)
            if person is None:
                continue
            fill_fields(person, c)
            claimed[person.pk] = person
            people_with_tmdb_id[c.tmdb_id] = person.pk
    else:
        # There are no remaining candidate set
        print('No candidate left without a Person attached.')
        print('All found  by tmdb or from the existing credits with Tmdb_id/name.')

    result['db_existing'] = len(people_with_tmdb_id) # as the 3 phases look through th DB
    #               UPDATE / CREATE PEOPLE
    # People already in credit without tmdb now Updated.
    # Now create the remaining people.
    # compare the remaning if some already exist in Db. add tmdbd and other if they dont

    # Update all claimed people (by existcredit and in DB name lookup)
    if claimed:
        print(f"{len(claimed)} claimed Person to update.")
        updated_people = update_existing_people(claimed.values())
        result['updated'] = updated_people
        if updated_people:
            print(f"updated people count: {updated_people}")

    # # CREATE. from here the remaining does not exist. // need to create them.
    remaining = candidates_remaining() # check how many are remaining
    new_p_tmdbid = [] #new people's tmdbid after bulk create.
    if remaining:
        print(f"- {len(remaining)} candidate(s) remaining without person instance.\n")
        print(f"Here, only the people who does not exist in DB. to Create!")
        new_p = build_new_people(remaining)
        new_people = bulk_create_people(new_p) # 1query
        new_p_tmdbid = [p.tmdb_id for p in new_people]
        result['created'] = len(new_people) # does it make a query? no right.
        print(f"Count new people created: {result['created']}")

        # refilter all the people by tmdb_id from pending
        #  (we need person.pk to later give to credit)
        new_p = Person.objects.filter(tmdb_id__in=new_p_tmdbid)
        for i, p in enumerate(new_p, start=1):
            claimed[p.pk] = p # needed here ?
            if p.tmdb_id != None:
                people_with_tmdb_id[p.tmdb_id] = p.pk # needed here ?
            if i <= 2:
                print(
                    f"{i} - {p}: tmdb_id:{p.tmdb_id} - "
                    f" pk:{p.pk} - popularity:{ p.popularity}"
                )
            if i == 3:
                print(f"and more...")

    remaining = candidates_remaining() # check how many are remaining, there shouldn't be any
    # print(f"\n- {len(remaining):} remaining candidate to people left: - {remaining}")
    if remaining == [] or remaining == None:
        print(
            f"All candidates have been set as Person (updated or created). "
            f"Total= {len(people_with_tmdb_id)}"
            )
    else:
        print(f"There seems to be orphans candidates left. remaining= {len(remaining)}")
        print(f"There shouldn't be.. Issue!")

    # credit_left_over ? means people not assigned in new format structure.
    # will be disassociated in sync_credits()
    if existing_credit and len(existing_credit_people) > 0:
        # this is not the right calcul, could be 3new credits, while 3 existing considered oscoletes.
        print(
            f"{len(existing_credit_people)} "
            f"Remaining Orphans (leftover) people from credits in DB."
            f"Not picked within the new incoming credits;"
            )
        
        result['extra/notincredit'] = len(existing_credit_people)
        for i, oprhan in enumerate(existing_credit_people):
            print(f"{i}: {oprhan}")
            if i == 2:
                print(f"and more...")
                break
    else:
        print(f"no leftover in the existing DB people of the credits.")

    print(f"People's result: {result}")
    # Must return all Pk, at least. // Best the list of credit added with their pk.
    # set a variable with the list of people/tmdb/pk or so for the credits
    return people_with_tmdb_id, result




# def purge_orphan_people() -> int:
#     """
#     Delete name-only people left without any credit (unmatched legacy rows).
#     Delete only name in credits of the movie that were not present in  pending_credits//CreateCandidate
#     """
#     deleted, _ = Person.objects.filter(tmdb_id__isnull=True, credits__isnull=True).delete()
#     return deleted
