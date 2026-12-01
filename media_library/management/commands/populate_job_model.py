import time
import logging
import os

from django.core.management.base import BaseCommand

from core.tools.wrappers import timer, num_queries
from devtools.services.debug_helper import _log_memory
from ...services.populate_jobs import seed_jobs
from ...models import Job


# Configure Logging
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG_DIR = os.path.join(BASE_DIR, "logs")
os.makedirs(LOG_DIR, exist_ok=True)  # Ensure the directory exists
LOG_FILE = os.path.join(LOG_DIR, "populate_job_model.log")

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


class Command(BaseCommand):
    help = "Populate the Job model with the whitelisted job names. Safe to re-run."

    @timer
    @num_queries
    def handle(self, *args, **options):
        _log_memory("Start command process.")
        start = time.perf_counter()

        # The Function that triggers the whole script
        new_jobs = seed_jobs()

        elapsed = time.perf_counter() - start
        self.stdout.write(
            self.style.SUCCESS(
                f"Done: {Job.objects.count()} jobs in table ({elapsed:.2f} seconds)."
            )
        )

        log_import = (
            f"SUMMARY: Person importer"
            f" -- {new_jobs} Created"
            f" -- runtime: {elapsed:.2f} seconds"
        )
        logger.info(log_import)

        _log_memory("End command process.")