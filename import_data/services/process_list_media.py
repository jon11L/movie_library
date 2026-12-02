import time

from django.db import transaction
from django.db.models import Q

from core.tools.helper_reusable_function import unique_slug, get_all_exist_slugs
from import_data.services.create_movies import save_or_update_movie 
from import_data.services.create_series import save_or_update_series 
from import_data.tools.media_update_check import check_update_since

from media_library.tools.get_jobs import get_jobs_name_pk_dict

from media_library.models import Movie, Serie
from person.models import Person


def set_missing_people_slug():
    ''' 
    Load all person without slug
    Set them and then Bulk_update
    '''

    # Load all Person without a slug, if any creates them.
    print(f"Loading Person and create unique slugs on missing")
    person = Person.objects.all()
    used_slugs = get_all_exist_slugs(person)
    # get person with missing slugs. loop over them and set slugs - then bulk update

    pers_missing_slugs = person.filter(
        Q(slug__isnull=True) | Q(slug='')
    )
    print(f"Count persons missing slugs: {pers_missing_slugs.count()}")
    if pers_missing_slugs.count() > 0:

        pers_to_update = []
        for p in pers_missing_slugs.iterator():
            p.slug = unique_slug(p.full_name, used_slugs)
            pers_to_update.append(p)

        update_pers = Person.objects.bulk_update(pers_to_update, ['slug'], batch_size=500)
        print(f"len new updt pers with slug: {update_pers}")
        return update_pers

    return None


def process_movie_list(self, list_movies, imported: dict):
    '''
    Process a batch of movie list from TMDB api response.\n
    Check if the movie already exist.\n
    send to check if enough to date to create/update\n
    
    return the count of imported/saved movies and skipped
    - count, created, updated, skipped
    '''

    job_names = get_jobs_name_pk_dict()
    print(f"job names cached.\n")

    for movie in list_movies:
        try:
            # time.sleep(1)
            imported['count'] += 1
            tmdb_id = movie['id']
            title = movie['title']
            self.stdout.write(
                f"\n" + "=" * 50 + "\n\n"
                f"passing movie {imported['count']}\n"
                f"Importing Movie title: {title} (ID: {tmdb_id})\n"
                )

            if movie['adult']:
                self.stdout.write(
                    self.style.WARNING(
                        f"Movie {tmdb_id} is marked as adult content. Skipping..."
                    )
                )
                imported["skipped"] += 1
                continue

            exist_movie = Movie.objects.filter(tmdb_id=tmdb_id).first()        
            # Check if media does not exists
            if not exist_movie:
                print(f"New movie (not found in our DB)")
                time.sleep(0.5)

                # grab and save Datas from api query in a new single movie's instance
                new_movie, created = save_or_update_movie(
                    tmdb_id, exist_movie, job_names=job_names
                )
                if new_movie:
                    imported['created'] += 1
                    self.stdout.write(
                        self.style.SUCCESS(f"Imported movie: **{new_movie}** \n")
                    )
                else:
                    imported["skipped"] += 1
                    self.stdout.write(
                        self.style.ERROR(
                            f"Cancel import of movie ID: {tmdb_id}. "
                            f"No sufficient data returned."
                        )
                    )

            else:
                print(f"Movie '{exist_movie}' exist (found in our DB)")
                # if the movie already exist, check when it was released and updated
                # and if it necessit a new update
                # Reduces unnecessary api calls if movie was recently updated in DB
                need_update, desired_updt_days = check_update_since(
                    exist_movie, "Movie"
                )

                if need_update == False:
                    self.stdout.write(self.style.WARNING(
                        f"{movie['title']} already exists in DB"
                        f"and was updated less than {desired_updt_days} days ago. "
                        " -- Skipping....\n"
                        f"\n" + "=" * 50 + "\n\n"
                        ))
                    imported['skipped'] += 1
                    continue

                else:
                    # proceed to update the movie's object data
                    time.sleep(0.5)

                    self.stdout.write(
                        self.style.WARNING(
                            f"'{movie['title']}' already exists in DB. "
                            f"-- Min-delay update of {desired_updt_days} days passed. "
                            f"-- Updating!\n"
                        )
                    )
                    new_movie, is_created = save_or_update_movie(
                        tmdb_id, exist_movie, job_names=job_names
                    )
                    # is_created should always be false here, as updating

                    if new_movie and not is_created:
                        imported['updated'] += 1
                        self.stdout.write(
                            self.style.SUCCESS(
                                f"Updated  movie: **{new_movie}**"
                                f"\n" + "=" * 50 + "\n\n"
                            )
                        )

                    elif not new_movie or is_created:
                        imported['skipped'] += 1
                        self.stdout.write(
                            self.style.WARNING(
                                f"**Cancel to save in DB. "
                                f"No movie or no sufficient data. Probably deleted. **"
                                f"\n" + "=" * 50 + "\n\n"
                            )
                        )

        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f"Error importing {movie['title']}: {e}")
            )
            imported["skipped"] += 1


    # Set missing slugs after new Person possibly created
    if imported['created'] > 0 or imported['updated'] > 0:
        try:
            with transaction.atomic():
                result = set_missing_people_slug()
                if not result:
                    print(f"no new slugs set")

        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f"Error generating Person slugs: {e}")
            )
            raise
    else:
        print(f"no movie created/updated, no slug to set")

    return imported


def process_serie_list(self, list_series, imported: dict, start_time: float):
    '''
    Process a batch of series from TMDB api response.\n
    return the count of imported/saved and skipped items
    - count, created, updated, skipped
    '''
    # Soon can maybe fusion it with the process_movie_list above into a process_media_list

    job_names = get_jobs_name_pk_dict()
    print(f"job names cached.\n")

    for serie in list_series:
        try:
            # ------- break here after 4 series so the Task does not run too long. --------
            # test check with timing. If over 15sec
            check_time = time.time()
            elapsed_time =  check_time - start_time

            if elapsed_time >= 12.0: # so the operation does not run too long
                self.stdout.write(f"Breaking after {imported['count']} series.\n")
                break

            imported["count"] += 1

            self.stdout.write(f"-------")  # debug print
            self.stdout.write(
                f"Importing *Serie {imported["count"]} (id: {serie['id']}*)"
            )  # debug print

            # Check if serie exists
            exist_serie = Serie.objects.filter(tmdb_id=serie['id']).first()

            if not exist_serie:
                print(f"New serie (not found in our DB)")
                time.sleep(0.5)

                new_serie, is_created = save_or_update_series(serie['id'], job_names=job_names)
                if new_serie:
                    imported['created'] += 1
                    self.stdout.write(
                        self.style.SUCCESS(
                            f"Imported serie: {serie['name']}\n"
                            f"\n" + "=" * 50 + "\n\n"
                        )
                    )
                else:
                    imported['skipped'] += 1
                    self.stdout.write(
                        self.style.WARNING(
                            f"Cancel to import serie: {serie['name']}. No data returned\n"
                            "Skipping....\n"
                            f"\n" + "=" * 50 + "\n\n"
                        )
                    )

            else:
                print(f"Serie '{exist_serie}' exist (found in our DB)")
                # if serie already exist, check when it was released and updated
                # and if it requires an update
                # Reduces unnecessary api calls if serie was recently updated in DB
                need_update, desired_updt_days = check_update_since(
                    exist_serie, "Serie"
                )

                if need_update == False:
                    # if time_difference.days < 14:
                    self.stdout.write(self.style.WARNING(
                        f"{serie['name']} already exists in DB "
                        f"and was updated less than {desired_updt_days} days ago.\n"
                        "-- Skipping....\n"
                        f"\n" + "=" * 50 + "\n\n"
                        ))
                    imported['skipped'] += 1
                    continue

                else:
                    # proceed to update the serie's object data
                    time.sleep(0.5)
                    self.stdout.write(
                        self.style.WARNING(
                            f"'{serie['name']}' already exists in DB. "
                            f"-- Min-delay update of {desired_updt_days} days passed. "
                            f"-- Updating!\n"
                        )
                    )
                    new_serie, is_created = save_or_update_series(serie['id'], job_names=job_names)

                    if new_serie and not is_created:
                        imported['updated'] += 1
                        self.stdout.write(
                            self.style.SUCCESS(
                                f"Updated  serie: **{new_serie}**"
                                f"\n" + "=" * 50 + "\n\n"
                            ))

                    elif not new_serie or is_created:
                        imported['skipped'] += 1
                        self.stdout.write(
                            self.style.WARNING(
                                f"**Cancel to save in DB. "
                                f"No serie or no sufficient data. Probably deleted. **"
                                f"\n" + "=" * 50 + "\n\n"
                            )
                        )

        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f"Error importing {serie.get('id', 'N/a')}: {e}")
            )
            imported["skipped"] += 1

    # Set missing slugs after new Person possibly created
    if imported['created'] > 0 or imported['updated'] > 0:
        try:
            with transaction.atomic():
                result = set_missing_people_slug()
                if not result:
                    print(f"no new slugs set")

        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f"Error generating Person slugs: {e}")
            )
            raise

    else:
        print(f"no movie created/updated, no slug to set")

    return imported
