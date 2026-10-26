import time

from django.core.management.base import BaseCommand

from ...services.populate_person import create_people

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

    def handle(self, *args, **options):
        dry_run = options["dry_run"]
        batch_size = options["batch_size"]

        start_time = time.time()
        
        # The Function that triggers the whole script
        create_people()

        end_time = time.time()
        elapsed_time = end_time - start_time
        self.stdout.write(self.style.SUCCESS(f" Command time: {elapsed_time:.2f} seconds."))