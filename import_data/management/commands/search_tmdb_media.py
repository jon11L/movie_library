import logging
import datetime
import time
import random
import os

from django.db import transaction
from django.core.management.base import BaseCommand

from core.tools.wrappers import timer, num_queries

from import_data.api_clients.TMDB.fetch_data import get_api_data
from import_data.services.process_list_media import process_movie_list, process_serie_list 
from media_library.models import *

# Configure Logging
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG_DIR = os.path.join(BASE_DIR, "logs")
os.makedirs(LOG_DIR, exist_ok=True)  # Ensure the directory exists
LOG_FILE = os.path.join(LOG_DIR, "tmdb_import_search.log")

logging.basicConfig(
    format="%(asctime)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)

# Create a logger instance for this module
logger = logging.getLogger(__name__)

# Create a FileHandler and attach it to the logger
file_handler = logging.FileHandler(LOG_FILE, mode="a")
file_handler.setFormatter(logging.Formatter("%(asctime)s - %(levelname)s - %(message)s"))
logger.addHandler(file_handler)

# Prevent duplicate logs (avoid propagation to the root logger)
logger.propagate = False


class Command(BaseCommand):
    help = 'Search and get a movie/serie data from TMDB'

    MAX_RESULTS = 4  # how many top results we go through

    @timer
    # @num_queries
    def handle(self, *args, **kwargs):
        '''
        Takes a string as an input <br>
        and make an APi call  to TMDB with the input to search for media. <br>
        Then uses: process_movie_list Or process_serie_list <br>
        depending on media_type listed.
        '''
        
        try:
            query = input("Movie or TV show name: ").strip()
        except (EOFError, KeyboardInterrupt):
            self.stdout.write("\nCancelled.")
            return

        # add check what is in the string, if this get more used.
        if not query:
            self.stdout.write(self.style.ERROR("No title entered. Nothing to do."))
            return

        # ---- 2. one search call ----
        data = get_api_data(t_type="multi_search", query=query)
        if not data:
            self.stdout.write(self.style.ERROR(
                "TMDB search failed (network or API error). Try again later."
            ))
            return

        # ---- 3. keep movie/tv only, take the first ones base with MAX_RESULT ----
        results = [
            r for r in data.get("results", [])
            if r.get("media_type") in ("movie", "tv")
            # if r.get("media_type") == "tv"
        ][: self.MAX_RESULTS]

        if not results:
            self.stdout.write(
                self.style.WARNING(f"No movie or TV result for '{query}'.")
            )
            return

        self.stdout.write(f"\nTop {len(results)} result(s) for '{query}':")
        for i, r in enumerate(results, start=1):
            name = r.get("title") or r.get("name") or "Untitled"
            date = r.get("release_date") or r.get("first_air_date") or "????"
            self.stdout.write(f"  {i}. [{r['media_type']}] {name} ({date[:4]}) - id {r['id']}")

        movies = [r for r in results if r["media_type"] == "movie"]
        series = [r for r in results if r["media_type"] == "tv"]

        imported = {"count": 0, "created": 0, "skipped": 0, "updated": 0, "runtime": 0.0}
        start = time.time()

        with transaction.atomic():

            # ---- 4. hand each group to its shared processor ----
            if movies:
                process_movie_list(self, movies, imported)

            if series:
                if process_serie_list:
                    process_serie_list(self, series, imported, start)
                else:
                    self.stdout.write(self.style.WARNING(
                        f"{len(series)} TV result(s) skipped: process_serie_list "
                        "is not extracted yet."
                    ))

            imported["runtime"] = round(time.time() - start, 2)
            self.stdout.write(self.style.SUCCESS(
                f"\nDONE: {imported['created']} created - {imported['updated']} updated - "
                f"{imported['skipped']} skipped/failed - {imported['runtime']}s"
            ))


            # check Db count after
            c_ep_aft = EpisodeCredit.objects.all().count()
            c_ep_credit_aft = EpisodeCredit.objects.all().count()
            c_season_cred_aft = SeasonCredit.objects.all().count()
            c_season_aft = Season.objects.all().count()
            c_movie_aft = Movie.objects.all().count()
            c_serie_aft = Serie.objects.all().count()
            c_media_credit_aft = MediaCredit.objects.all().count()
            c_pers_aft = Person.objects.all().count()

            print(
                f"DB after:"
                f"\n{c_movie_aft }(movie){c_serie_aft}(serie) --> credit {c_media_credit_aft}"
                f"\ncount season: {c_season_aft } --> credits:{c_season_cred_aft}(season)"
                f"\ncount episode: {c_ep_aft} --> credits:{c_ep_credit_aft}(ep)"
                f"\ncount person: {c_pers_aft}"
                f""
            )

            transaction.set_rollback(True) # Cancel all DB performed operation  // To remove when all set.

        log_import = (
            f"SUMMARY: Multi-search (import)"
            f" -- {imported['created']} Created"
            f" -- {imported['updated']} updated"
            f" -- {imported['skipped']} Skipped/Failed"
            f" -- runtime: {imported['runtime']} seconds"
        )

        # saved log in file report import.
        logger.info(log_import)
        self.stdout.write(self.style.SUCCESS(log_import))



# DB before:
# 51488(movie)8968(serie) --> credit 597225
# count season: 43354 -->  credits:247634(season)
# count episode: 1884869 -->  credits:1884869(ep)
# count person: 515983




# ------ To import a single serie ---- // NOT IN USE. //
# def import_serie(request, tmdb_id):
#     '''Import a movie in making a request to TMDB api and store it in the database'''
#     print(f"request importing a new serie")
#     try:
#         if request.method == 'GET' and request.user.is_superuser:

#             try:
#                 # check if the movie is already in our database
#                 exisiting_serie = Serie.objects.get(tmdb_id=tmdb_id)
#                 print(f"Serie already exists: serie {exisiting_serie.id}: {exisiting_serie.title}")
#                 return JsonResponse({
#                     'status': 'already exists in DB',
#                     'tmdb_id': exisiting_serie.tmdb_id,
#                     'serie_id': exisiting_serie.id,
#                     'title': exisiting_serie.title
#                 }, status=200)

#             # if the movie is not then we try to fetch it.
#             except Serie.DoesNotExist:

#                 result = add_series_from_tmdb(tmdb_id)

#                 # Determine appropriate HTTP status code
#                 status_code = {
#                     'added': 201,
#                     'exists': 200,
#                     'error': 404
#                 }.get(result['status'], 400)

#                 return JsonResponse(result, status=status_code)
#         else:
#             print(f"Unauthorized access to 'import_serie' page.")
#             messages.error(request, "You are not authorized to import series")
#             return redirect('main:home')

#     except Exception as e:
#         messages.error(request, "the page seem to experience some issue, please try again later")
#         print(f" error :{e}")
#         return JsonResponse({
#             'status': 'error',
#             'message': 'An unexpected error occurred'
#         }, status=500)
