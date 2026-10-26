import time
 
from django.core.management.base import BaseCommand
 
from ...models import Job
from ...services.populate_jobs import seed_jobs
 
 
class Command(BaseCommand):
    help = "Populate the Job model with the whitelisted job names. Safe to re-run."
 
    def handle(self, *args, **options):
        start = time.perf_counter()

        # The Function that triggers the whole script
        seed_jobs()

        elapsed = time.perf_counter() - start
        self.stdout.write(
            self.style.SUCCESS(
                f"Done: {Job.objects.count()} jobs in table ({elapsed:.2f} seconds)."
            )
        )
