from ..models import Job


def get_jobs_name_pk_dict()  -> dict[str, int]:
    """ 
    create a dict of all job names with their Pks. <br>
    - Cache it with a dict for the whole import.
    - update 'job_names_cached' if empty. 
    - would be only 1 query total, instead of 1 per media obj.
    """
    jobs = dict(Job.objects.order_by().values_list('name', 'pk'))
    missing = set(Job.JobType.values) - jobs.keys()
    if missing:
        # if model were not seeded/populated, it will throw error.
        raise RuntimeError(f"Jobs not seeded: {sorted(missing)}. Run seed_jobs() first.")

    return jobs
