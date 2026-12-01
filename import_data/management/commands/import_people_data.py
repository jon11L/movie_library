import logging
import datetime
import time
import random
import os

from django.core.management.base import BaseCommand

from core.tools.wrappers import timer, num_queries

from import_data.api_clients.TMDB.fetch_data import get_api_data
from import_data.services.create_movies import save_or_update_movie
from import_data.tools.media_update_check import check_update_since
from import_data.tools.build_endpoint_import import get_page
# models
from media_library.models import Movie


# ==============    TO REVIEW, MIGHT JUST DELETE -- OUTDATED TRIAL FILE ==========

# Configure Logging
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG_DIR = os.path.join(BASE_DIR, "logs")
os.makedirs(LOG_DIR, exist_ok=True)  # Ensure the directory exists
LOG_FILE = os.path.join(LOG_DIR, "people_updated_tmdb.log")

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
    help = 'Import people data from TMDB'

    @timer
    @num_queries
    def handle(self, *args, **kwargs):
        self.import_people()

    def import_people(self):
        """
        Bulk import strategy:
        1. Get the list of people who doesn't have Bio, DOB means haven't been updated
        + if created_at == updated_at
        2.
        3. Log results for created, updated and skipped.
        """
        MAX_RETRIES = 3
        retry = 0  # Track the number of retries in case of failure
        start_time = time.time()

        # to keep track of the import,
        # passed & returned in process_batch_movies(). Then logged at the end.
        imported = {
            'count' : 0,
            # 'created' : 0,
            'skipped' : 0,
            'updated' : 0,
            'runtime': 0.0
        }
