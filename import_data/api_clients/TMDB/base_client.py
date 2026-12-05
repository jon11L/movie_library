'''
import_data/api_clients/TMDB/base_client.py
'''
import os
from dotenv import load_dotenv
import requests
import datetime
import random

load_dotenv()


class TMDBClient:
    BASE_URL = "https://api.themoviedb.org/3"

    def __init__(self):
        '''
        instantiate the ACCESS_TOKEN and HEADERS authorization for the TMDB API
        in order get  access to their apis endpoints.
        '''
        self.ACCESS_TOKEN = os.getenv('TMDB_READ_ACCESS_KEY')
        if not self.ACCESS_TOKEN:
            raise ValueError("TMDB API key not found")

        self.HEADERS =  {
                "accept": "application/json",
                "Authorization": f"Bearer {self.ACCESS_TOKEN}"
                }


    def get_authorization(self):
        ''' this function check the authorization of the user , validtiy of the api key '''
        suffixe_url = "authentication"
        try:
            url = self.BASE_URL + suffixe_url
            headers = self.HEADERS

            response = requests.get(url, headers=headers)
            time = datetime.datetime.now() # to add some logging purposes

            print(response.text, "\n") # log the response
            print(f"API call was made on the {time}.\n{response}") # log the time taken to call the API

            return response.json()

        except Exception as e:
            print(f"An error occurred while calling the TMDb API: {e}")
            return None


    def generate_url(self, *args, **kwargs):
        '''
        Allow to receive different keyword argument to build the corresponding url.
        to hit the tmdb api.\n
        Different kwargs: page, endoints, tmdb_id, t_type(target_type eg. movie_list or serie)
        '''
        # this i could create generic function to return the URL for all type)
        page = kwargs.get("page")
        endpoint = kwargs.get("endpoint")
        query_type = kwargs.get("query_type")
        # update = kwargs.get("update")
        adult = 'include_adult=false'
        sorting = [
            "popularity.desc",
            "popularity.asc",
            "release_date.desc",
            "vote_count.desc",
        ]

        print(f"{page} -- {endpoint} --- {query_type} --- {kwargs.get('update')} --{kwargs.get('tmdb_id')}")
        try:
            # Getting the URL for a page/list of movie
            if query_type == "movie_list":
                if endpoint == "discover":
                    sort_by = random.choice(sorting)
                    url = f"{self.BASE_URL}/discover/movie?{adult}&language=en-US&page={page}&sort_by={sort_by}"
                elif endpoint == "changes":
                    url = f"{self.BASE_URL}/movie/{endpoint}?language=en-US&page={page}&{kwargs.get('select_date')}"
                else:
                    url = f"{self.BASE_URL}/movie/{endpoint}?language=en-US&page={page}"

            # Getting the URL for a single movie
            elif query_type == 'movie_detail':
                url = f"{self.BASE_URL}/movie/{kwargs.get('tmdb_id')}?append_to_response=videos,credits,images"

            elif query_type == 'tv': # api call for list of TV-Show.
                if endpoint == "discover":
                    sort_by = random.choice(sorting)
                    url =f"{self.BASE_URL}/discover/tv?{adult}&include_null_first_air_dates=false&language=en-US&page={page}&sort_by={sort_by}"
                elif endpoint == 'changes':# updates
                    url = f"{self.BASE_URL}/tv/{endpoint}?language=en-US&page={page}&{kwargs.get('select_date')}" 
                else:
                    url = f"{self.BASE_URL}/tv/{endpoint}?page={page}" 

            # Getting the URL for a single serie
            elif query_type == 'serie': # Url for serie detail
                url = f"{self.BASE_URL}/tv/{kwargs.get('tmdb_id')}?append_to_response=videos,credits,external_ids,images"

            # Getting the URL for a season of a serie
            elif query_type == 'season': # season and episode details
                url = f"{self.BASE_URL}/tv/{kwargs.get('tmdb_id')}/season/{kwargs.get('season_number')}?append_to_response=videos,credits,images"

            # Getting the multi search URL endpoint
            elif query_type == 'multi_search':
                url = f"{self.BASE_URL}/search/multi?query={kwargs.get('query')}&{adult}&language=en-US&page=1"

            elif query_type == "person_detail":
                url = f"{self.BASE_URL}/person/{kwargs.get('tmdb_id')}?append_to_response=images"

            else:
                # No recognized type of query
                print(f"Unknown t_type: {query_type}")
                return None

            print(f"Url: {url}")
            return url

        except KeyError as e:
            print(f"-- An error occurred while generating the URL:")
            print(f"Missing required argument: \n{e}\n")
            return None

        except Exception as e:
            print(f"-- An error occurred while generating the URL: \n{e}\n")
            return None


# search for individual movie
# 'https://api.themoviedb.org/3/search/movie?query=cchch&include_adult=false&language=en-US&page=1' \
# Will return possibly several title
# Get only the exact title


# Search for a person
# 'https://api.themoviedb.org/3/search/person?query=john&include_adult=false&language=en-US&page=1' \


# https://api.themoviedb.org/3/search/multi?query=ichi-the-killer&include_adult=false&language=en-US&page=1
