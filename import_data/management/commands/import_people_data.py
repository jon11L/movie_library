"""
import_data/management/commands/import_people_data.py

    Command file that take 'limit' amount of people and fetch their details with Tmbd api <br>
    default params: --limit 50 --throttle 0.1

"""
import logging
import datetime
import time
import os

from django.db import IntegrityError, transaction
from django.core.management.base import BaseCommand

from core.tools.wrappers import timer, num_queries
from import_data.api_clients.TMDB.fetch_data import get_api_data
from person.tools.helper_queries import bulk_update_people, get_people_without_details
from ...tools.enrich_people import set_data_to_person
# models
from person.models import Person


# Configure Logging
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG_DIR = os.path.join(BASE_DIR, "logs")
os.makedirs(LOG_DIR, exist_ok=True)  # Ensure the directory exists
LOG_FILE = os.path.join(LOG_DIR, "tmdb_fetch_person_details.log")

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
    help = "Fetch biography/birth data from TMDB for people that don't have it yet."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=50, help="Max API calls this run.")
        parser.add_argument("--throttle", type=float, default=0.2, help="Seconds between calls.")
        # parser.add_argument(
        #     "--purge-orphans", action="store_true",
        #     help="Delete name-only people that no longer have any credit.",
        # )

    @timer
    # @num_queries :  6 queries.
    def handle(self, *args, **kwargs):
        self.import_people(**kwargs)

    def import_people(self, **kwargs):
        """
        Updating Person detail Bulk import strategy:
        1. Get the list of people who details_fetched = False.
        2.  fetch Person  details with tmdb API
        3. set the values attributes on fields. - Append to a list
        4. Bulk_update the list of Person.
        5. Log results for created, updated and skipped.
        """
        MAX_RETRIES = 3
        retry = 0  # Track the number of retries in case of failure
        start_time = time.time()

        print(f" limit: {kwargs['limit']} - throttle: {kwargs["throttle"]}")

        # to keep track of the import,
        stats = {
            'count' : 0,
            'skipped' : 0,
            'updated' : 0,
            'runtime': 0.0
        }

        pers_to_update = []
        fields_to_update = [
            "imdb_id",
            "bio",
            "birth_date",
            "death_date",
            "birth_place",
            "profile_images",
            "details_fetched",
            "popularity",
            "updated_at",
        ]

        list_p = get_people_without_details(limit=kwargs["limit"])
        stats["count"] = len(list_p)

        # with transaction.atomic():
        for person in list_p:
            print(f" Updating: {person} -- popularity: {person.popularity}")
            time.sleep(kwargs["throttle"])
            try:
                # get the data of the person
                data = get_api_data(query_type="person_detail", tmdb_id=person.tmdb_id)
                
            except Exception:  # one bad person must not stop the run
                logger.exception("Enrichment failed for person %s", person.pk)
                continue

            if not data: # data will be a single person as search by tmdb
                stats["skipped"] += 1
                continue

            # data = enrich_person(person)
            pers_to_update.append(set_data_to_person(person, data))

        people_updated = bulk_update_people(pers_to_update, fields_to_update)
        print(f"result people upddated: {people_updated}")
        stats["updated"] = people_updated

        print(f"final result:\n{stats}")
        # transaction.set_rollback(True) # Cancel all DB performed operation 
        # To remove when all set.

        stats["runtime"] = round(time.time() - start_time, 2)

        log_import = (
            f"SUMMARY: Peple details (import)"
            f" -- {stats['count']} Count"
            f" -- {stats['updated']} updated"
            f" -- {stats['skipped']} Skipped/Failed"
            f" -- runtime: {stats['runtime']} seconds"
        )

        # saved log in file report import.
        logger.info(log_import)
        self.stdout.write(self.style.SUCCESS(log_import))