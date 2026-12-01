import datetime

from import_data.api_clients.TMDB.fetch_data import get_api_data
# models
from person.models import Person

def _parse_date(value):
    try:
        return datetime.datetime.strptime(value, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None



def enrich_person(person: Person) -> bool:
    """One API call. Returns True when details were stored."""
    data = get_api_data(t_type="person_detail", tmdb_id=person.tmdb_id)
    # person.details_attempts += 1

    if not data:
        # person.save(update_fields=["details_attempts", "updated_at"])
        return False

    imdb = data.get("imdb_id") or None
    if imdb and Person.objects.filter(imdb_id=imdb).exclude(pk=person.pk).exists():
        imdb = None  # unique column: never let one bad row break the batch

    person.imdb_id = imdb or person.imdb_id
    person.bio = data.get("biography") or ""
    person.birth_date = _parse_date(data.get("birthday"))
    person.death_date = _parse_date(data.get("deathday"))
    person.birth_place = (data.get("place_of_birth") or "")[:255]
    person.profile_images = data.get("profile_path") or person.profile_images
    # person.known_for_department = data.get("known_for_department") or person.known_for_department
    person.details_fetched = timezone.now()
    person.save()
    return True



def enrich_people(limit: int = 200, throttle: float = 0.05) -> dict:
    """
    Enrich at most `limit` people, most-credited first, then most popular.
    `limit` is the API budget for this run; `throttle` is the pause between calls.
    """
    queue = list(
        Person.objects.filter(
            tmdb_id__isnull=False,
            details_fetched=False,
            # details_attempts__lt=MAX_DETAIL_ATTEMPTS,
        )
        .annotate(n_credits=Count("credits"))
        .order_by("-n_credits", F("popularity").desc(nulls_last=True), "pk")[:limit]
    )
    stats = {"ok": 0, "failed": 0}
    for person in queue:
        try:
            ok = enrich_person(person)
        except Exception:  # one bad person must not stop the run
            logger.exception("Enrichment failed for person %s", person.pk)
            ok = False
        stats["ok" if ok else "failed"] += 1
        time.sleep(throttle)
    return stats