from django.utils.text import slugify

from media_library.models import Genre

GENRE_NAME_MAP = {
    "Sci-Fi & Fantasy":   ["Science Fiction", "Fantasy"],
    "Action & Adventure": ["Action", "Adventure"],
    "Sci-Fi":             ["Science Fiction"],
    "War & Politics":     ["War", "Politics"],
}

def sync_genres(media, raw_genres):
    """
    Loop over the tmdb data genres on the media <br>
    Finds or creates Genre instance from the raw_genres, <br>
    then sets them on the media object. <br>

    Find a way to reduce query, as it does one per genre.
    """
    genres_wanted = [] # store the PK of all genres accepted, to be set
    genres_name = []
    print(f"\nsync_genres():")
    print(f"genres received from tmdb: {[ i['name'] for i in raw_genres]}")

    # 1 - Build list of wanted genre
    for item in raw_genres:
        raw_name = item["name"].strip()
        # Normalize name if needed
        for name in GENRE_NAME_MAP.get(raw_name, [raw_name]): # wrap default in list because it expects a list
            if name not in genres_name:
                genres_name.append(name)

    # 2 - query for any existing genres 
    exist_genres: dict[str, int] = dict(Genre.objects.filter(name__in=genres_name).values_list('name', 'pk'))
    print(f"existing genres: {[g for g in exist_genres]}")
    
    # 3 - create non existing genres -- store pks to be set.
    for name in genres_name:
        if name not in exist_genres:
            genre, created = Genre.objects.get_or_create(
                name=name,
                defaults={"slug": slugify(name)}
            )
            if created:
                print(f"  [Genre] New genre created: '{name}'")
            genres_wanted.append(genre.pk)
        else:
            genres_wanted.append(exist_genres[name])

    # 4 - attach/set the genres to media. create the Link instance media_genres
    media.genres.set(genres_wanted) # adds only the new ones and removes only the ones longer present in genre_objects 
