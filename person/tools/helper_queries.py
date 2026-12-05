'''
Tooling file, that will include regular queries with Person model.
'''
from django.db.models import Q
from core.tools.helper_reusable_function import get_all_exist_slugs, unique_slug

from ..models import Person


def bulk_update_people(people_update_list: list, fields_list: list):
    '''
    Here does a bulk update on People <br>
    - people_update_list: iterable of Person instances <br>
    - fields_list : the current fields to be updated
    '''
    print(f"bulk update the following:\n{people_update_list}")
    for i, p in enumerate(people_update_list):
        print(
            f"{i}: name:'{p.full_name}' - DOB:'{p.birth_date}' - b_place:'{p.birth_place}'"
            f"\nimages:{p.profile_images}"
            )
    num = Person.objects.bulk_update(people_update_list, fields_list)
    return num



def set_missing_people_slug():
    ''' 
    - Load all person without slug.
    - Load all existing slug.
    - Compare,set them and then Bulk_update.
    '''

    # Load all Person without a slug, if any creates them.
    print(f"Loading Person and create unique slugs on missing")
    person = Person.objects.all()
    used_slugs = get_all_exist_slugs(person)
    # get person with missing slugs. loop over them and set slugs - then bulk update

    pers_missing_slugs = person.filter(
        Q(slug__isnull=True) | Q(slug='')
    )
    print(f"Count persons missing slugs: {pers_missing_slugs.count()}")
    if pers_missing_slugs.count() > 0:

        pers_to_update = []
        for p in pers_missing_slugs.iterator():
            p.slug = unique_slug(p.full_name, used_slugs)
            pers_to_update.append(p)

        update_pers = Person.objects.bulk_update(pers_to_update, ['slug'], batch_size=500)
        print(f"len new updt pers with slug: {update_pers}")
        return update_pers

    return None



def get_people_without_details(limit: int):
    """
    Enrich at most `limit` people, most-credited first, then most popular.
    `limit` is the API budget for this run; `throttle` is the pause between calls.
    """
    qs = list(
        Person.objects.filter(
            tmdb_id__isnull=False,
            details_fetched=False,
        )
        .order_by("-popularity")[:limit]
    )
    return qs







# def purge_orphan_people() -> int:
#     """
#     Delete name-only people left without any credit (unmatched legacy rows).
#     Delete only name in credits of the movie that were not present in  pending_credits//CreateCandidate
#     """
#     deleted, _ = Person.objects.filter(tmdb_id__isnull=True, credits__isnull=True).delete()
#     return deleted
