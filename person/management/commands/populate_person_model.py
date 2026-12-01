import time
import logging
import os
from django.core.management.base import BaseCommand

from core.tools.wrappers import timer, num_queries
from devtools.services.debug_helper import _log_memory
from ...services.populate_person import create_people


# Configure Logging
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG_DIR = os.path.join(BASE_DIR, "logs")
os.makedirs(LOG_DIR, exist_ok=True)  # Ensure the directory exists
LOG_FILE = os.path.join(LOG_DIR, "populate_person_model.log")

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
    help = "Generate slugs for Seasons models based on their titles."

    # allow to run this function without saving into the database / for testing
    def add_arguments(self, parser):
        '''
        Custom arguments alowing to tweak around the command.\n
        *--dry-run* allow to run this function without saving into the database / for testing

        '''
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Run the command without saving changes to the database."
        )

        # allow to decide on batch size as an argument when running the script
        parser.add_argument(
            "--batch-size",
            type=int,
            default=1000,   # sensible default
            help="Number of rows to process per batch (default: 1000)",
        )

    @timer
    @num_queries
    def handle(self, *args, **options):
        _log_memory("Start command process.")
        dry_run = options["dry_run"]
        batch_size = options["batch_size"]
        start_time = time.time()
        
        # The Function that triggers the whole script
        new_people = create_people()

        end_time = time.time()
        elapsed_time = end_time - start_time
        self.stdout.write(self.style.SUCCESS(f" Command time: {elapsed_time:.2f} seconds."))
        
        log_import = (
            f"SUMMARY: Person importer"
            f" -- {new_people} Created"
            f" -- runtime: {elapsed_time:.2f} seconds"
        )
        logger.info(log_import)

        _log_memory("End command process.")