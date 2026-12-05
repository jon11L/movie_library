
'''
import_data/tools/test_set_credits.py
'''
from django.utils import timezone

from core.tools.helper_reusable_function import parse_date
# models
from person.models import Person


def set_data_to_person(person: Person, data: dict):
    """Set the value from data payload into person instance"""

    imdb = data.get("imdb_id") or None
    # set several profiles images
    images = data.get('images', {}).get('profiles', {})[0:4]
    img_list = [img['file_path'] for img in images]

    # set the values on fields.
    person.imdb_id = imdb
    person.bio = data.get("biography", '')[:2000]
    person.birth_date = parse_date(data.get("birthday"))
    person.death_date = parse_date(data.get("deathday"))
    person.birth_place = data.get("place_of_birth", "")
    person.profile_images = img_list[:4]  # Limit to 4 images
    person.popularity = data.get("popularity", 0)
    person.details_fetched = True
    person.updated_at = timezone.now()

    return person   # Return the Person object instead and append to a list for bulk_update


