from ..models import Job

def seed_jobs():
    """
        Create the Job rows (credits point at them). Safe to repeat. <br>
        Populate the Job model with the JOB_NAMES list (copy from Job.JobType choice)
    """
    print(f"-- Populating Job's model")
    for name in Job.JobType:
        obj, created = Job.objects.get_or_create(name=name)
        if created:
            print(f"job: '{obj}' created.")
    job_count = Job.objects.count()
    print(f"Total job listed: {job_count}")
    
    return job_count