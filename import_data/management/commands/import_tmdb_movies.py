'''
import_data/management/commands/import_tmdb_movies.py
'''

import logging
import time
import random
import os

from django.core.management.base import BaseCommand

from core.tools.wrappers import timer, num_queries

from import_data.api_clients.TMDB.fetch_data import get_api_data
from import_data.tools.build_endpoint_import import get_page
from import_data.services.process_list_media import process_movie_list


# Configure Logging
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG_DIR = os.path.join(BASE_DIR, "logs")
os.makedirs(LOG_DIR, exist_ok=True)  # Ensure the directory exists
LOG_FILE = os.path.join(LOG_DIR, "tmdb_import_movies.log")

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
    help = 'Import movies from TMDB'


    @timer
    # @num_queries
    def handle(self, *args, **kwargs):
        self.import_movies()

    def import_movies(self):
        """
        Bulk import strategy:
        1. Fetch a list of movies varying upon on the selected endpoint
        2. On specific days,fetch from top pages eg. 1 or 2 to grab latest content.
        3.  call: loop through each movie from the TMDB Id provided to query their data 
        4. Check if the movies already exists otherwise saves it in the database.
        5. Log results for created, updated and skipped.
        """
        MAX_RETRIES = 3
        retry = 0  # Track the number of retries in case of failure
        start_time = time.time()

        # to keep track of the import,
        # passed & returned in process_batch_movies(). Then logged at the end.
        imported = {
            'count' : 0,
            'created' : 0,
            'skipped' : 0,
            'updated' : 0,
            'runtime': 0.0
        }

        endpoints = ("popular", "top_rated", "now_playing", "upcoming", "discover")

        while retry < MAX_RETRIES:
            endpoint = random.choice(endpoints)
            page = get_page(endpoint) # select a date depending on the endpoint and if a date for top pages.

            self.stdout.write(
                f"Fetching movies from '{endpoint}' list, With page n: {page}\n"
            )

            # 1. FETCH API DATA
            try:
                list_movies = get_api_data(
                    page=page,
                    endpoint=endpoint,
                    query_type = 'movie_list'
                    # update=False
                    )

                if not list_movies or len(list_movies['results']) <= 5:
                    raise ValueError(
                        "No movies list found or too few results."
                    )

            except ValueError as value_e:
                retry += 1
                self.stdout.write(
                    f"(ValueError Exception) No movies list found or too few results."
                    f" page={page}, endpoint={endpoint}."
                    f"\nError message: '{value_e}'"
                    )
                
                if retry < MAX_RETRIES:
                    self.stdout.write(self.style.WARNING(
                        f"Retrying... Attempt {retry}/{MAX_RETRIES} "
                        f"in {retry * 4} seconds"
                    ))
                    time.sleep(retry * 4)
                continue

            except Exception as e:
                retry += 1
                self.stdout.write(
                    f"(Exception) No movies list found or too few results."
                    f"page={page}, endpoint={endpoint}."
                    f"\n(Exception) Error message: '{e}'"
                    )
                
                if retry < MAX_RETRIES:
                    self.stdout.write(self.style.WARNING(
                        f"Retrying... Attempt {retry}/{MAX_RETRIES} "
                        f"in {retry * 4} seconds"
                    ))
                    time.sleep(retry * 4)
                continue

            # 2. PROCESS MOVIES
            self.stdout.write(
                "Processing the list of movies.\n"
                f"\n" + "=" * 50 + "\n\n"
            )
            # process the list of movie to check and create new objects
            batch = process_movie_list(self, list_movies['results'], imported)
            imported = batch

            break # break the while Loop if page is reached

        # --- If all retries failed, exit early ---
        if retry == MAX_RETRIES:
            self.stdout.write(
                self.style.ERROR(
                    "Max retries reached. Could not fetch updated movies."
                    "-- Task ending.\n"
                )
            )
            return # Stop the function here.

        end_time = time.time()
        elapsed_time = end_time - start_time
        imported['runtime'] = round(elapsed_time, 2)

        # final summary, logs result into file:
        self.stdout.write(
            self.style.SUCCESS(
                f"\nImport batch of movies completed: "
                f"\n'{imported['count']}' movies processed\n"
            )
        )

        log_import = (
            f"SUMMARY: Movies (import)"
            f" -- {imported['created']} Created"
            f" -- {imported['updated']} updated"
            f" -- {imported['skipped']} Skipped/Failed"
            f" -- runtime: {imported['runtime']} seconds"
        )

        # saved log in file report import.
        logger.info(log_import)
        self.stdout.write(self.style.SUCCESS(log_import))



#   # Determine appropriate HTTP status code
#   status_code = {
#       'added': 201,
#       'exists': 200,
#       'error': 404
