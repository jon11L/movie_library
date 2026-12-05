'''
import_data/api_clients/TMDB/fetch_data.py
'''
import time
import requests

from .base_client import TMDBClient


def get_api_data(*args, **kwargs): 
    """
    Pass on kwargs argument to generate_url()\n
    Build the Headers connection for TMDB api\n
    send a request, check the success of the response\n
    3 Retry attempts if the response fails\n

    Fetch paginated list of popular movies
    With the following variable arguments:
    - kwargs should contains the following  
    - endpoint = kwargs.get("endpoint") -> for filter selection (eg. popular, upcoming)
    - page = kwargs.get("page") -> the page to hit the api
    - query_type = kwargs.get("query_type") -> the model type that is targeted 
    (eg. Movie, Serie, Season)
    """
    # update = kwargs.get("update")
    MAX_RETRIES = 3
    retry = 0
    tmdb_client = TMDBClient()
    data = {}

    # Retry logic
    while retry < MAX_RETRIES:
        # pass the same data as in get_api_data(*args, **kwargs) 
        try:
            url = tmdb_client.generate_url(*args, **kwargs)
            headers = tmdb_client.HEADERS

            if not url:
                retry += 1
                print(
                    'Reason: Url empty.\n'
                    f'Retrying... Attempt {retry}/{MAX_RETRIES} in {retry}seconds\n'
                    )
                time.sleep(retry)
                continue
        
            response = requests.get(url, headers=headers)
            print(f"API call made: {url}")  # debug print
            if response.status_code == 200:
                # Successful response. Returns the json data and stops here.
                print(f"Response received. success: {response.status_code}\n")
                data = response.json()
                return data
            
            elif response.status_code == 34:
                retry += 1
                print(
                    'Reason: The resource you requested could not be found.\n'
                    f'response: "{response}", status: "{response.status_code}"\n'
                    f'Retrying... Attempt {retry}/{MAX_RETRIES} in {retry*3}seconds\n'
                    )
                time.sleep(retry*3)
            else:
                retry += 1
                # if Url response fails, it try agains and to catch exception why it failed 
                print(
                    f"Response api call failed.\n"
                    f"Response:'{response}', status:{response.status_code}\n"
                    f"Retrying... Attempt {retry}/{MAX_RETRIES} in {retry*3}seconds\n"
                )
                time.sleep(retry*3)

        except requests.exceptions.RequestException as e:
            retry += 1
            print(
                f"Request exception Error getting '{kwargs.get('query_type')}' with url: {url}\n"
                f"Error Reason: {e}\n"
                f"trying again same endpoint: in {retry*3}\n"
                "--------------\n"
                )
            time.sleep(retry*3)

        except Exception as e:
            retry += 1
            print(
                f"Failed, An error occurred while fetching the '{kwargs.get('query_type')}' of media with url: {url}\n"
                f"Error Reason: {e}\n"
                f"Retrying... Attempt {retry}/{MAX_RETRIES}\n"
                f"trying again same endpoint:{kwargs.get("endpoint")}-page{kwargs.get("page")} in {retry*3}seconds\n"
                "---------------\n"
                )
            time.sleep(retry*3)
        
    if retry == MAX_RETRIES:
        print(
            "Max retries reached. Call failed.\n"
            f"Could not fetch successful result for '{kwargs.get('query_type')}' with url: \n{url}."
            )
        return data # exit this query call if max retries reached

    print("--------Max retries reached. Exiting.----(Check for possible error with URL)")


# got the following error when importing update movies, also with import new movies:

# Request exception Error getting 'movie_detail' with url: https://api.themoviedb.org/3/movie/1549262?append_to_response=videos,credits,images
# Error Reason: HTTPSConnectionPool(host='api.themoviedb.org', port=443): Max retries exceeded with url: /3/movie/1549262?append_to_response=videos,credits,images (Caused by NameResolutionError("<urllib3.connection.HTTPSConnection object at 0x7cc70a4d9400>: Failed to resolve 'api.themoviedb.org' ([Errno -3] Temporary failure in name resolution)"))
# trying again sane endpoint: in 3
