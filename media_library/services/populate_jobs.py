from ..models import Job

def seed_jobs():
    """
        Create the Job rows (credits point at them). Safe to repeat. <br>
        Populate the Job model with the JOB_NAMES list (copy from Job.JobType choice)
    """
    print(f"-- Populating Job's model")
    # Job = apps.get_model("media_library", "Job")

    for name in Job.JobType:
    # for name in JOB_NAMES:
        obj, created = Job.objects.get_or_create(name=name)
        if created:
            print(f"job: '{obj}' created.")

    print(f"Total job listed: {Job.objects.count()}")
        # Job.save
