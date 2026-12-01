import datetime

def parse_date(value):
    """
    Turn any variable with datetime value into a datetime object. <br>
    with format: "%Y-%m-%d"
    """
    try:
        return datetime.datetime.strptime(value, "%Y-%m-%d").date()
    
    except (TypeError, ValueError):
        # If the release date is not available, it stays set to None
        print(f"Invalid date format: {value}")
        return None




def get_all_slugs(people) -> set[str]:
    '''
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
    slugs = set(people.values_list('slug'))

    print(f"some slugs: {[s for i, s in enumerate(slugs) if i <= 4]}")
    print(f"Got all slug: {len(slugs)} slugs fetched")
    return slugs
