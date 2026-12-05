'''
core/tools/helper_reusable_function.py
'''
import datetime

from django.utils.text import slugify


def parse_date(value):
    """
    Turn any variable with datetime value into a datetime object. <br>
    with format: "%Y-%m-%d"
    """
    if not value:  # None or "" is normal for TMDB (e.g. deathday of living people)
        return None

    try:
        return datetime.datetime.strptime(value, "%Y-%m-%d").date()
    
    except (TypeError, ValueError):
        # If the release date is not available, it stays set to None
        print(f"Invalid date format: {value}")
        return None


def get_all_exist_slugs(obj) -> set[str]:
    '''
    pass a list of object instances and get all the existing slugs <br>
    Get all existing slug into a set()
    it will load hundred thousands of value...
    <hr>
                    #### WARNING
    Find a way to best use it. Only once per Media  <br>
    (May be later possible once, per media list?) <br>
    ### Perhaps do not set slug at all until the end of command? 
    filter any person with slug__isnull=True then process to slugify them.
    slug cannot interfer with the identification of a Person.
    '''

    print(f"Get all people slugs for future creation to ensure unique")
    slugs: set[str] = set()
    # slugs = {p.slug for p in people}
    slugs = set(obj.values_list('slug', flat=True))

    print(f"some slugs: {[s for i, s in enumerate(slugs) if i <= 4]}")
    print(f"Got all slug: {len(slugs)} slugs fetched")
    return slugs


def unique_slug(name: str, used: set):
    """'Tom Hanks' -> 'tom-hanks', or 'tom-hanks-2' if taken. Not ASCII -> 'person'."""
    base = slugify(name) or "person"
    slug, n = base, 2
    while slug in used:
        slug = f"{base}-{n}"
        n += 1
    used.add(slug)
    return slug
