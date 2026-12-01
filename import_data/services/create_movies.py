import datetime
import traceback
import random

from django.db import transaction
from django.utils import timezone

from core.tools.helper_reusable_function import parse_date
from import_data.api_clients.TMDB.fetch_data import get_api_data
from import_data.tools.check_media_validity import check_movie_validity
from import_data.tools.build_genre_field import sync_genres
from import_data.tools.tmdb_data_extract_credits import set_credits_and_people
from import_data.services.set_credits import sync_credits
from import_data.tools.set_people import process_candidates_to_people
# Models
from media_library.models import Movie
from person.models import Person


# in future maybe add movie if exist, might be beneficial for check up.
# eg. if incoming data poster_image < than in DB then don'T touch.
def save_or_update_movie(tmdb_id: int, exist_movie, job_names=None):
    """
    - Fetches a single movie and retrive it's corresponding  datas from TMDB API\n
    - Then create or update the movie and records it in the database.
    """
    try:
        # Fetch movie details from TMDB API
        data = get_api_data(
            t_type = 'movie_detail',
            tmdb_id=tmdb_id
            )

        # check if te API was called correctly and returned the datas
        if not data:
            print(f"Failed to fetch movie data from TMDB api with ID: {tmdb_id}")
            return  None, False
        else:
            print(f"Movie found with TMDB ID: {tmdb_id}")

        # initialize empty list, for future jsonfield reference ...
        director = []
        writers = []
        cast = []
        yt_trailer = []
        spoken_languages = []
        release_date = None
        movie_credit = {} # will hold the credit data from tmdb, expect a dict


        # Extract trailer from the combined response
        trailer_data = data.get("videos", {}).get("results", [])

        second_trailer = [] # append optional "Featurette"
        for trailer in trailer_data:
            if trailer['site'] != "YouTube":
                continue
            if trailer["type"] in ["Trailer", "Teaser"]:
                yt_trailer.append(
                    {"website": trailer["site"], "key": trailer["key"]}
                )
            if trailer["type"] in ["Featurette"]:
                second_trailer.append(
                    {"website": trailer["site"], "key": trailer["key"]}
                )

        print(f"trailer count: {len(yt_trailer)}")
        if len(yt_trailer) <= 3:
            need = 6 - len(yt_trailer) # Set to keep 6 trailers max
            for i in second_trailer[:need]:
                yt_trailer.append(i)

        languages = data.get("spoken_languages", [])
        spoken_languages = [language["english_name"] for language in languages]

        production = [
            company["name"] for company in data.get("production_companies", [])
        ]  # List of production companies

        # Convert the release date to a datetime object if it exists
        if data.get('release_date'):
                # If the release date is not available, it stays set to None
                release_date = parse_date(data.get('release_date'))
                print(f"release_date is: {release_date}")


        select_posters = [] # will append the images to it and keep the urls only
        select_banners = [] 
        # Fetch and store images
        images = data["images"]

        # Fetch and store posters images
        posters = images.get("posters", [])
        if posters is not None:
            select_posters = [sel['file_path'] for sel in posters[:4]] 

        # adding the main poster
        if data.get('poster_path') and data.get('poster_path') not in select_posters:
            # append the original poster // to 1st element
            select_posters.insert(0, data.get('poster_path')) 
        elif data.get('poster_path') and data.get('poster_path') in select_posters:
            # remove the identical 'main' poster, to append it to the beginning
            try:
                select_posters.remove(data.get('poster_path'))
                select_posters.insert(0, data.get('poster_path'))
            except ValueError as e:
                print(traceback.format_exc())
                print(f"Value error: {e}\n")
                print(f"Could not remove the poster path to append to first index.")

        poster_images = select_posters # set to save in the object

        # Fetch and store Banner images
        banners = images.get("backdrops", [])
        if banners is not None:
            select_banners = [sel['file_path'] for sel in banners[:4]] 

        # adding the main banner
        if data.get('backdrop_path') and data.get('backdrop_path') not in select_banners :
            # append the original banner // to 1st element
            select_banners.insert(0, data.get('backdrop_path')) 
        elif data.get('backdrop_path') and data.get('backdrop_path') in select_banners:
            # remove the identical 'main' banner, to append it to the beginning
            try:
                select_banners.remove(data.get('backdrop_path'))
                select_banners.insert(0, data.get('backdrop_path'))
            except ValueError as e:
                print(traceback.format_exc())
                print(f"Value error: {e}\n")
                print(f"Could not remove the poster path to append to first index.")

        banner_images = select_banners # set to save in the object

        # Will be soon removed as the new M2M Genres function correctly
        genre = [genre["name"] for genre in data.get("genres", [])]

        # Extract credits from the combined response
        movie_credit = data.get('credits', {}) # expects a dict

        # ---- ** Here will have to update to go fetch new model MediaCast ** -----
        
        # Create a sync Job func like with Genre. 
        # So it checks if the Job already exists or creates it and assigns it.
        
        # it will get or create the person' instance and then assign the role in MediaCast
        if movie_credit:
            for person in movie_credit.get("crew", []):

                if person["job"] == "Director":
                    director.append(person["name"])

                # append the writers for the Writer field
                if person["job"] in ["Writer", "Screenplay"]:
                    writers.append(person["name"])

        # Top 18 cast members (takes the name and role)
        cast = [
            {"name": member["name"], "role": member["character"]}
            for member in movie_credit.get("cast", [])
        ]

        # ------ Will check if the movie fetched has enough data to be saved --------
        # store in a Dict to pass in the check_movie_validity function
        processed_data = {
            "production": production,
            "director": director,
            "writers": writers,
            "cast": cast,
            # "genre": genre,
            "genre": [genre["name"] for genre in data.get("genres", [])],
            "release_date" : release_date,
            "spoken_languages" : spoken_languages,
            "poster_images": poster_images,
            "banner_images": banner_images,
            "youtube_trailer": yt_trailer
        }

        # Check if the movie has enough data to be saved in the database
        # if not valid, it will not be saved and return None, False
        is_valid = check_movie_validity(data, processed_data)

        if is_valid:
            print(f"movie: {data.get("title")} passes validity data-check. Saving the movie")
        else:
            # did not pass the validity check, does not save, stop here.
            print(f"movie: '{data.get("title")}' did not pass the validity data-check. NOT saving the movie")
            return None, False

        # Store the new movie in DB

        defaults={
            # External unique identifier
            'imdb_id' : data.get("imdb_id") or None,
            # Core Movie Details
            "original_title" : data.get("original_title"),
            "title" : data.get("title") or data.get("original_title"),  # Use original_title if title is missing
            "release_date" : release_date,
            "origin_country" : data.get("origin_country"),
            "original_language" : data.get("original_language"),
            "production" : production, # List of production companies

            # ---- ** Here will have to update to go fetch new model MediaCast ** -----
            "director" : director,
            "writer" : writers,
            "casting" : cast[:18],
            #
            "length" : data.get("runtime"),
            "status": data.get('status'),
            "vote_average" : data.get("vote_average"),
            "overview" : data.get("overview"),
            "budget" : data.get("budget"),
            "revenue" : data.get("revenue"),
            "tagline" : data.get("tagline"),
            "spoken_languages" : spoken_languages,
            # Metrics
            "vote_count" : data.get("vote_count"),
            "popularity" : data.get("popularity"),
            # images & trailer
            "poster_images" : poster_images,
            "banner_images" : banner_images,
            "trailers" : yt_trailer,
            "updated_at": timezone.now(),
            }

        with transaction.atomic():
            movie, created = Movie.objects.update_or_create(
                tmdb_id=data.get('id'), # check if the movie is already existing in the database
                    defaults=defaults
                    )

            # Sync genres after save — M2M requires the object 'movie' to have a pk first
            sync_genres(movie, data.get("genres", [])) # 2 query min / rarely +1,2

            # once Media is created, we can now create the MediaCast instances for the movie
            set_credits_and_people(movie, 'movie', data, created, job_names=job_names)

            # transaction.set_rollback(True) # Cancel all DB performed operation

        # print(f"movie: '{movie.title}' {'-- Created.' if created else '-- Updated.'}")
        print(f"movie: '{data.get('title')}")
        
        return (movie, created)

    except Exception as e:
        print(traceback.format_exc() ,'\n')
        # print(f"an error occurred while saving/updating movie: '{movie_data.get('id')}-{movie_data.get('title')}' ", str(e))
        print(f"an error occurred while saving/updating movie: '{tmdb_id}' ", str(e))
        return None, False
