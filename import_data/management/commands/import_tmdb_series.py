'''
import_data/management/commands/import_tmdb_series.py
'''
import logging
import time
import random
import os

from django.core.management.base import BaseCommand

from core.tools.wrappers import timer, num_queries

from import_data.api_clients.TMDB.fetch_data import get_api_data
from import_data.tools.build_endpoint_import import get_page
from import_data.services.process_list_media import process_serie_list
# models
from media_library.models import Serie

# Configure Logging
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG_DIR = os.path.join(BASE_DIR, "logs")
os.makedirs(LOG_DIR, exist_ok=True)  # Ensure the directory exists
LOG_FILE = os.path.join(LOG_DIR, "tmdb_import_series.log")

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
    help = 'Import series data from TMDB'

    @timer
    # @num_queries
    def handle(self, *args, **kwargs):
        self.import_list_series()

    def import_list_series(self):
        """
        Bulk import strategy:
        1. Fetch a list of series varying upon on the selected endpoint
        2. loop through each serie to query their data 
        3. call: loop through each movie from the TMDB Id provided to query their data
        4. Check if the series already exists otherwise saves it in the database.
        5. Log result for created, updated and skipped.
        """
        # instantiate variable to keep track of import and retry policy
        MAX_RETRIES = 3
        retry = 0
        start_time = time.time()

        imported = {
            'count' : 0,
            'created' : 0,
            'skipped' : 0,
            'updated' : 0,
            'runtime': 0.0
        }

        endpoints = (
            "popular", "top_rated",
            "on_the_air", "discover",
            "airing_today"
            )

        # retry feature if the url page brings error (eg. out of range).
        while retry < MAX_RETRIES:
            endpoint = random.choice(endpoints)
            page = get_page(endpoint)

            self.stdout.write(
                f"Fetching series from '{endpoint}' list, With page n: {page}"
                )

            # 1. FETCH API DATA
            try:
                list_series = get_api_data(
                    page=page,
                    endpoint=endpoint,
                    query_type='tv'
                    # update = False
                    )

                if not list_series or len(list_series['results']) <= 5:
                    raise ValueError("No series list found or too few results.")

            except ValueError as value_e:
                retry += 1
                self.stdout.write(
                    f"(ValueError Exception) No series list found or too few results. "
                    f"page={page}, endpoint={endpoint}."
                    f"\nError: {value_e}"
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
                    f"(Exception) Error getting series"
                    f"page={page}, endpoint={endpoint}. \nError: {e}\n"
                    )
                
                if retry < MAX_RETRIES:
                    self.stdout.write(self.style.WARNING(
                        f"Retrying... Attempt {retry}/{MAX_RETRIES} "
                        f"in {retry * 4} seconds"
                    ))
                    time.sleep(retry * 4)
                continue

            # 2. PROCESS SERIES
            self.stdout.write(
                f"Processing the list of series.\n" + "=" * 50 + "\n\n")

            # loop and run through all the serie fetched.
            batch = process_serie_list(
                self, list_series["results"], imported, start_time
            )
            imported = batch
            break # if list_series exist then break out of the Loop


        # If all retries failed, exit early // Log it
        if retry == MAX_RETRIES:
            self.stdout.write(self.style.ERROR(
                "Max retries reached. Could not fetch imported series. -- Task ending."
                ))
            return 

        end_time = time.time()
        elapsed_time = end_time - start_time
        imported['runtime'] = round(elapsed_time, 2)

        log_import = (            
            f"SUMMARY: Series (import)"
            f" -- {imported['created']} Created"
            f" -- {imported['updated']} updated"
            f" -- {imported['skipped']} Skipped/Failed"
            f" -- runtime: {imported['runtime']} seconds"
            )

        # saved log in file report import.
        logger.info(log_import)
        self.stdout.write(self.style.SUCCESS(log_import))
