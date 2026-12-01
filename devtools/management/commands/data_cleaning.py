from typing import Any
import time, datetime
from datetime import date

from django.core.management.base import BaseCommand
from media_library.models import Media, Movie


class Command(BaseCommand):
    help = 'Command script to clean data, removing Media entries with unsufficient data.'

    def add_arguments(self, parser):
        '''
        Custom arguments alowing to tweak around the command.\n
        **--dry-run** allow to run this function without saving into the database / for testing\n
        **--batch-size INT:** llow to decide on batch size as an argument when running the script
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

    def handle(self, *args: Any, **options: Any) -> str | None:
        dry_run = options["dry_run"]
        batch_size = options["batch_size"]
        self.check_media_data_sufficient(dry_run, batch_size)

    def check_media_data_sufficient(self, dry_run, batch_size):
        '''
        Loop through Media (Movies and Series) and check if they have sufficient data or remove
        '''
        count = 0
        corrupt_count = 0
        start_time = time.time()

        media = (
            Media.objects.filter(media_type='movie')
            .select_related("movie", "serie")
            .prefetch_related("genres")
        )

        total = media.count()
        print(f"total Medias to go through: {total}\n")

        # print("The following movies miss too much data")
        # loops through the movies in batches
        for start in range(0, total, batch_size):
            time.sleep(1)
            end = start + batch_size
            batch = media[start:end]

            for m in batch:
                media_pk = m.pk
                count += 1
                check, result = self.pass_media_in_check(m)
                if check == False:
                    corrupt_count += 1
                    print(f"-{count}: -- film: {m}-({media_pk}), - Score: {check} - {result}/50\n")

                    if dry_run:
                        pass
                    else:
                        m.delete()

            if corrupt_count >= 1:
                print(f"\n\n {corrupt_count} movies does not have enough data. Deleted!!")
            else:
                print(f"\n\n {corrupt_count} movies missing too much data.")

        end_time = time.time()
        elapsed_time = end_time - start_time
        self.stdout.write(self.style.SUCCESS(f"time: {elapsed_time:.2f} seconds."))

    def pass_media_in_check(self, media):
        '''
        Check which fields are missing and return True or False depending on the score
        '''
        BASE_SCORE = 50 # if missing data, point are subtracted according to the priority set
        LOW = 1 # (11 fields), 
        MEDIUM = 2 # (8 fields), 
        HIGH = 4.5 # (5)
        MIN_REQUIRED_SCORE = 30

        today = datetime.date.today()
        is_valid = True

        if media.release_date and media.release_date > today:
            # Movie has a future release date
            MIN_REQUIRED_SCORE = 26
        elif media.release_date and media.release_date > media.updated_at.date():
            # Media was not updated since release. Worth more flexbility and an update
            MIN_REQUIRED_SCORE = 27
        else:
            # Movie already released or no release date found
            MIN_REQUIRED_SCORE = 30

        all_datas = {
            # high priority
            "title": {
                "value": bool(media.title),
                "priority": HIGH,
            },
            # "director": {
            #     "value": len(media.director) > 0,
            #     "priority": HIGH,
            # },
            # "casting": {"value": len(media.casting) > 0, "priority": HIGH},
            "poster_images": {
                "value": len(media.poster_images) > 0,
                "priority": HIGH,
            },
            "release_date": {
                "value": bool(media.release_date),
                "priority": HIGH,
            },
            # medium priority
            "genre": {
                "value": len(media.genres.all()) > 0,
                "priority": MEDIUM,
            },
            "production": {
                "value": len(media.production) > 0,
                "priority": MEDIUM,
            },
            "banner_images": {
                "value": len(media.banner_images) > 0,
                "priority": MEDIUM,
            },
            "trailers": {
                "value": media.movie.trailers is not None and len(media.movie.trailers) > 0,
                "priority": MEDIUM,
            },
            # "writers": {
            #     "value": len(media.writer) > 0,
            #     "priority": MEDIUM,
            # },
            "length": {
                "value": media.movie.length is not None
                and media.movie.length > 0,
                "priority": MEDIUM,
            },
            "overview": {"value": bool(media.overview), "priority": MEDIUM},

            "imdb_id": {"value": bool( media.movie.imdb_id if media.media_type == 'movie' else media.serie.imdb_id ), "priority": MEDIUM},


            # low priority
            "original_title": {
                "value": bool(media.original_title),
                "priority": LOW,
            },
            "origin_country": {
                "value": media.origin_country is not None and len(media.origin_country) > 0,
                "priority": LOW,
            },
            "original_language": {
                "value": bool(media.original_language) or len(media.origin_language) > 0,
                "priority": LOW,
            },
            "vote_average": {
                "value": media.vote_average is not None
                and (
                    type(media.vote_average) == int
                    if media.release_date and media.release_date > today
                    else media.vote_average > 0
                ),
                "priority": LOW,
            },

            "status": {"value": bool(media.status), "priority": LOW},
            "tagline": {"value": bool(media.tagline), "priority": LOW},
            "spoken_languages": {
                "value": media.spoken_languages is not None and len(media.spoken_languages) > 0,
                "priority": LOW,
            },
            # "released": {"value": movie_data.get("status") == "Released", "priority": low},
            "vote_count": {
                "value": media.vote_count is not None
                and (
                    type(media.vote_count) == int
                    if media.release_date and media.release_date > today
                    else media.vote_count > 0
                ),
                "priority": LOW,
            },
            "popularity": {
                "value": media.popularity is not None
                and (
                    type(media.popularity) == float
                    if media.release_date and media.release_date > today
                    else media.popularity > 0
                ),
                "priority": LOW,
            },
        }


        if media.media_type == 'movie':
            # add fields director, writer, casting
            all_datas.update(
                {
                    "director": {
                        "value": len(media.movie.director) > 0,
                        "priority": HIGH,
                    },
                    "writers": {
                        "value": len(media.movie.writer) > 0,
                        "priority": MEDIUM,
                    },
                    "casting": {"value": len(media.movie.casting) > 0, "priority": HIGH},
                    "budget": {
                        "value": media.movie.budget is not None
                        and (
                            type(media.movie.budget) == int
                            if media.release_date and media.release_date > today
                            else media.movie.budget > 0
                        ),
                        "priority": LOW,
                    },
                    "revenue": {
                        "value": media.movie.revenue is not None
                        and (
                            type(media.movie.revenue) == int
                            if media.release_date and media.release_date > today
                            else media.movie.revenue > 0
                        ),
                        "priority": LOW,
                    },
                }
            )
        # For series, check in together with the season and episode if there is data
        # More to check
        # elif media.media_type == 'serie':
        #     all_datas.update(
        #         {
        #             "casting": {"value": len(media.casting) > 0, "priority": HIGH},
        #         }
        #     )

        # loop through processed fields, check how many fields are missing
        # and how much point taken out per priority
        missing_fields = [field for field, data in all_datas.items() if not data['value']]

        result = 0
        score = [data['priority'] for field, data in all_datas.items() if not data['value']]
        for s in score:
            result += s

        if BASE_SCORE - result <= MIN_REQUIRED_SCORE:
            # if BASE_SCORE - result == MIN_REQUIRED_SCORE:
            # print(f" Too many missing fields! BREAK! No import. -- score: {BASE_SCORE - result}/{BASE_SCORE}")
            is_valid = False
            print(
                f"-- missing fields: {len(missing_fields)}, {missing_fields}.\n"
                f"-- missing score: {result} -- {score}"
            )

        return is_valid, BASE_SCORE - result
