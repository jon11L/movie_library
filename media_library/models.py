import random

from django.db import models
from django.contrib.postgres.fields import ArrayField
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, MaxValueValidator
from django.templatetags.static import static
from django.utils.text import slugify

from core.models import BaseModel
from  person.models import Person

# Create your models here.
class Genre(models.Model):
    '''
    ### Genre model to store different existing genres for Media(Movie & Tvshow).
    '''
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(unique=True)


    class Meta:
        db_table            = "genre"
        verbose_name        = "Genre"
        verbose_name_plural = "Genres"
        ordering            = ["name"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)


class Media(BaseModel):
    '''
    ### Media model to store common information for both movies and series.

    <br/>

    #### This Media model is Parent model in a Multi-Table Inheritance and is inherited by Movie and Serie models.
    Media will create a one-to-one relationship with the child models.
    
    <br/>

    ### Model inherits from BaseModel, which provides these fields:
        - created_at
        - updated_at
        - is_active
        - slug

        <br>
    
    ### The Media model contains fields that are common to both movies and series, such as:
        - title -- charfield
        - original_title -- charfield
        - release_date -- datefield
        - origin_country -- jsonfield
        - original_language -- charfield
        - production -- jsonfield
        - vote_average -- floatfield
        - vote_count -- integerfield
        - popularity floatfield
        - overview -- textfield      
    '''
    MOVIE = "movie"
    SERIE = "serie"
    MEDIA_TYPE_CHOICES = [(MOVIE, "Movie"), (SERIE, "Serie")]

    media_type = models.CharField(max_length=10, choices=MEDIA_TYPE_CHOICES, db_index=True)

    original_title = models.CharField(max_length=255, blank=True, null=True)
    title = models.CharField(max_length=255, null=False, blank=False)
    overview = models.TextField(blank=True, null=True)
    tagline = models.TextField(blank=True, null=True)  # Movie's tagline/slogan
    genre = models.JSONField(blank=True, null=True)  # will be a list of strings
    genres = models.ManyToManyField(
        'Genre',
        related_name="media",
        blank=True,
    )

    release_date = models.DateField(blank=True, null=True)
    origin_country = models.JSONField(blank=True, null=True)  # list of strings
    original_language = models.CharField(max_length=50, blank=True, null=True)
    spoken_languages = models.JSONField(blank=True, null=True)  # list of strings
    # Cast and Prod

    people = models.ManyToManyField(
        "person.Person", through="MediaCredit", related_name="media", blank=True
    )   # always use .distinct() when filtering through it

    production = models.JSONField(blank=True, null=True)  # list of strings

    # -- ext_id field to contains different vote platform: TMDB - IMDB - Rottentomatoes ...
    # [{"website": "IMDB", "vote": "8.5"}, {"website": "Rotten Tomatoes", "vote": "7.9"}]
    vote_average = models.FloatField(
        validators=[MinValueValidator(0.0), MaxValueValidator(10.0)],
        help_text="Select a value between 0 and 10.",
        blank=True,
        null=True,
    )  # for TMDB rating

    vote_count = models.IntegerField(blank=True, null=True)
    # imdb_rating = models.FloatField(blank=True, null=True)  # to fetch externally their rating
    popularity = models.FloatField(blank=True, null=True)

    # images & trailers
    banner_images = ArrayField(
        models.CharField(max_length=255), default=list, blank=True
        )  # ['images].get("backdrops")
    poster_images = ArrayField(
        models.CharField(max_length=255), default=list, blank=True
    )  # ['images].get("posters")

    status = models.CharField(
        max_length=255, blank=True, null=True
    )  # e.g., Released, Post Production
    adult = models.BooleanField(default=False)


    class Meta:
        db_table = "media"
        verbose_name = "Media"
        verbose_name_plural = "Media"
        ordering = ["-id"]


    def __str__(self):
        return self.title

    # The below functions are to format the fields for a better human readable display.
    def render_genres(self):
        """
        return the Media.genres from the M2M Genre model without quotes and [],
        only comma-separated string.
        """
        # list_genres = self.genres.values_list('name', flat=True)
        # hit stored prefect cache while values_list creates a new query to the database
        list_genres = self.genres.all()

        if list_genres:
            genres = " - ".join(g.name for g in list_genres)
            return genres
        return "N/a"

    def render_production(self):
        """
        return the Media.production attribute in without quotes and [],
        only comma-separated string.
        """
        if self.production:
            production = ", ".join(self.production)
            return production
        return "N/a"

    def render_vote_average(self):
        """return the Media.vote_average with a rounded number"""
        if self.vote_average:
            return round(self.vote_average, 1)
        else:
            return 0

    def render_origin_country(self):
        """
        return the Media.origin_country with a comma-separated string
        """
        if self.origin_country:
            origin_country = ", ".join(self.origin_country)
            return origin_country
        return "N/a"

    def render_spoken_languages(self):
        """
        return the Media.spoken_languages with a comma-separated string
        """
        if self.spoken_languages:
            spoken_languages = ", ".join(self.spoken_languages)
            return spoken_languages
        return "N/a"

    def render_banner(self):
        """
        append prefix 'https://image.tmdb.org/t/p/w1280' to the Media.banner_images url\n
        in order to be a valid url to display it.\n
        Fallback to a default static image if no banners are available
        """
        if self.banner_images:
            if len(self.banner_images) >= 2:
                num = random.randint(0, len(self.banner_images) - 1)
                banner = f"https://image.tmdb.org/t/p/w1280{self.banner_images[num]}"  # for a width1280

            else:
                banner = f"https://image.tmdb.org/t/p/w1280{self.banner_images[0]}"  # for a width1280
            return banner
        # return static(
        #     "images/default_banner_photo.jpg"
        # )  # default banner image if None set.
        # as it uses as a background image on the frontend.

    def render_poster(self):
        """
        append prefix 'https://image.tmdb.org/t/p/w500' to the Media.poster_images url\n
        in order to build a valid url to fetch.\n
        Fallback to a default static image if no posters are available
        """
        if self.poster_images:
            poster = f"https://image.tmdb.org/t/p/w500{self.poster_images[0]}"  # for a width500
            # if len(self.poster_images) >= 2:
            #     num = random.randint(0, len(self.poster_images) -1)
            #     poster = f"https://image.tmdb.org/t/p/w500{self.poster_images[num]}" # for a width500
            # else:
            #     poster = f"https://image.tmdb.org/t/p/w500{self.poster_images[0]}" # for a width500
            return poster
        return static("images/default_poster_photo.jpg")

    def render_release_date(self):
        """return the Episode.release_date in a formatted string version"""
        if self.release_date:
            release_date = self.release_date.strftime("%b. %d, %Y")
            return release_date
        return "N/a"


    def render_directors(self):
        """
        Job + Person must have been predetched already in the view calling this method.
        return the list of person with Job='Director' in media.credits where credit.job.name='Director' attribute in without quotes and [],
        only comma-separated string.
        """

        # if self.credits:
        #     print(f"self.credits works as media.credits")

            # people = [p.full_name for p in self.people.all() if self.credits.job.name == 'Director']
            # # director = ", ".join()
            # # return director
            # return people
        # return "N/a"


    # def render_writers(self):
    #     """
    #     return the Movie.writer attribute in without quotes and [],
    #     only comma-separated string.
    #     """
    #     if self.writer:
    #         writer = ", ".join(self.writer)
    #         return writer
    #     return "N/a"



class Movie(Media):
    '''
    ### Movie model to store movie information.
    - Inherits from Media model, with additional fields specific to movies.
    '''
    # Cast and Prod
    director = models.JSONField(blank=True, null=True)  # list of strings
    writer = models.JSONField(blank=True, null=True)  # list of strings
    casting = models.JSONField(
        blank=True, null=True
    )  # list of dicts: [{"name": actor_name, "role": character_name}, ..]
    length = models.IntegerField(blank=True, null=True)
    trailers = models.JSONField(blank=True, null=True)
    # Metrics
    budget = models.IntegerField(blank=True, null=True)
    revenue = models.BigIntegerField(blank=True, null=True)
    # external ids
    tmdb_id = models.IntegerField(unique=True, blank=True, null=True)  
    imdb_id = models.CharField(unique=True, max_length=20, blank=True, null=True)

    class Meta:
        db_table = "movie"
        verbose_name = "Movie"
        verbose_name_plural = "Movies"
        ordering = ["-id"]

    def save(self, *args, **kwargs):
        self.media_type = Media.MOVIE
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title

    def render_length(self):
        """
        return the Movie.length with a formatted string
        (e.g., 1h 30m)
        """
        if self.length and self.length > 0:
            minutes = self.length % 60
            hours = self.length // 60
            if hours == 0:
                return f"{minutes}min"

            elif hours > 0 and minutes <= 9:
                return f"{hours}h0{minutes}"
            else:
                return f"{hours}h{minutes}"
        return "N/a"

    def render_director(self):
        """
        return the Movie.director attribute in without quotes and [],
        only comma-separated string.
        """
        if self.director:
            director = ", ".join(self.director)
            return director
        return "N/a"


    def render_writer(self):
        """
        return the Movie.writer attribute in without quotes and [],
        only comma-separated string.
        """
        if self.writer:
            writer = ", ".join(self.writer)
            return writer
        return "N/a"


class Serie(Media):
    '''
    ### Serie model to store TV series information.
    - Inherits from Media model, with additional fields specific to series.
    '''
    first_air_date = models.DateField(blank=True, null=True)  # ["first_air_date"]
    last_air_date = models.DateField(blank=True, null=True)  # ["last_air_date"]
    # created_by will fall into Crew /MediaCredit
    created_by = models.JSONField(blank=True, null=True)  # ["created_by"]
    # external ids
    tmdb_id = models.IntegerField(unique=True, blank=True, null=True)  
    imdb_id = models.CharField(unique=True, max_length=20, blank=True, null=True)

    class Meta:
        db_table = "serie"
        verbose_name = "Serie"
        verbose_name_plural = "Series"
        ordering = ["-id"]


    def save(self, *args, **kwargs):
        self.media_type = Media.SERIE
        self.release_date = self.first_air_date
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title

    def render_created_by(self):
        """return the Serie.production attribute in without quotes and [],
        only comma-separated string.
        """
        if self.created_by:
            created_by = ", ".join(self.created_by)
            return created_by
        return "N/a"


# Maybe point Season to Media instead of serie
class Season(BaseModel):

    serie = models.ForeignKey(Serie, on_delete=models.CASCADE, related_name="seasons")
    name = models.CharField(max_length=255, blank=True, null=True)
    season_number = models.IntegerField(null=False)
    overview = models.TextField(blank=True, null=True)
    # producer will fall into Crew /MediaCredit
    producer = models.JSONField(max_length=255, blank=True, null=True)
    # casting will fall into Cast /MediaCredit
    casting = models.JSONField(blank=True, null=True)

    people = models.ManyToManyField(
        "person.Person", through="SeasonCredit", related_name="seasons", blank=True
    )   # always use .distinct() when filtering through it

    poster_images = ArrayField(
        models.CharField(max_length=255), default=list, blank=True
    )  # ['images].get("posters")

    trailers = models.JSONField(blank=True, null=True)
    # external sources ID
    tmdb_id = models.IntegerField(unique=True, null=True, blank=True)
    # add imdb_id for future references eg. ratings, availability, extra info


    class Meta:
        db_table = "season"
        unique_together = ("serie", "season_number")
        verbose_name = "Season"
        verbose_name_plural = "Seasons"
        ordering = ["serie", "season_number"]


    def __str__(self):
        if f"Season {str(self.season_number)}" == self.name:
            return f"{self.name}"
        else:
            return f"Season {self.season_number} - {self.name}"

    def render_poster(self):
        """
        append prefix 'https://image.tmdb.org/t/p/w500' to the season.poster_images url\n
        in order to be a valid url to display it.\n
        Fallback to a default static image if no posters are available
        """
        if self.poster_images:
            if len(self.poster_images) >= 2:
                num = random.randint(0, len(self.poster_images) - 1)
                poster = f"https://image.tmdb.org/t/p/w500{self.poster_images[num]}"  # for a width1280

            else:
                poster = f"https://image.tmdb.org/t/p/w500{self.poster_images[0]}"  # for a width1280
            # poster = f"https://image.tmdb.org/t/p/w500{self.poster_images[0]}" # for a width500
            return poster
        return static(
            "images/default_poster_photo.jpg"
        )  # default banner image if None set.


    def render_avg_episode_length(self):
        """return the average episode length of the season with a formatted string
        (e.g., 1h 30m)
        """
        episodes = self.episodes.all().values_list("length", flat=True)
        if episodes and episodes.count() > 0:
            total_length = sum(ep for ep in episodes if ep is not None)
            avg_length = total_length // episodes.count()
            minutes = avg_length % 60
            hours = avg_length // 60
            if total_length == 0:
                return "N/a"

            if hours == 0:
                return f"{minutes}min"

            elif hours > 0 and minutes <= 9:
                return f"{hours}h0{minutes}"
            else:
                return f"{hours}h{minutes}"
        return "N/a"


class Episode(BaseModel):
    """
    
    """
    season = models.ForeignKey(
        Season, on_delete=models.CASCADE, related_name="episodes"
    )
    episode_number = models.IntegerField(
        null=False
    )  # loop through ["episodes"] first then: ["episode_number"]
    title = models.CharField(max_length=255, blank=True, null=True)  # ["name"]
    overview = models.TextField(blank=True, null=True)  # ["overview"]
    length = models.IntegerField(
        help_text="Average episode length in minutes",
        validators=[MinValueValidator(1)],
        blank=True,
        null=True,
    )  # ["runtime"]

    release_date = models.DateField(blank=True, null=True)  # [""air_date""]
    # guest_star, director, writer will fall into Crew /MediaCredit
    people = models.ManyToManyField(
        "person.Person", through="EpisodeCredit", related_name="episodes", blank=True
    )   # always use .distinct() when filtering through it


    guest_star = models.JSONField(
        blank=True, null=True
    )  # ["credits", {}] ["guest_stars", {}]
    director = models.JSONField(blank=True, null=True)
    writer = models.JSONField(blank=True, null=True)  # when ['job'] = Writer
    # image
    banner_images = ArrayField(
        models.CharField(max_length=255), default=list, blank=True
    )  # ['images].get("stills")

    # external sources ID
    tmdb_id = models.IntegerField(
        unique=True, null=True, blank=True
    )  # allow to find the content id in TMDB

    class Meta:

        db_table = "episode"
        unique_together = ("season", "episode_number")
        verbose_name = "Episode"
        verbose_name_plural = "Episodes"
        ordering = ["season", "episode_number"]

    def __str__(self):
        if f"Episode {str(self.episode_number)}" == self.title:
            return f"{self.title}"
        else:
            return f"Episode {self.episode_number} - {self.title}"

    def render_length(self):
        """return the episode length with a formatted string
        (e.g., 1h 30m)
        """
        if self.length:
            minutes = self.length % 60
            hours = self.length // 60
            if hours == 0:
                return f"{minutes}min"

            elif hours > 0 and minutes <= 9:
                return f"{hours}h0{minutes}"
            else:
                return f"{hours}h{minutes}"
        return "N/a"

    def render_director(self):
        """return the Movie.director attribute in without quotes and [],
        only comma-separated string.
        """
        if self.director:
            director = ", ".join(self.director)
            return director
        return "N/a"

    def render_writer(self):
        """return the Movie.wrtier attribute in without quotes and [],
        only comma-separated string.
        """
        if self.writer:
            writer = ", ".join(self.writer)
            return writer
        return "N/a"

    def render_release_date(self):
        """return the Episode.release_date with a formatted string"""
        if self.release_date:
            release_date = self.release_date.strftime("%b. %d, %Y")
            return release_date
        return "N/a"

    def render_banner(self):
        """
        append prefix 'https://image.tmdb.org/t/p/w1280' to the episode.poster_images url\n
        return the Movie.banner_poster with a formatted string
        Fallback to a default static image if no banners are available.
        """
        if self.banner_images and self.banner_images[0] != None:
            banner = f"https://image.tmdb.org/t/p/w1280{self.banner_images[0]}"
            return banner
        return static(
            "images/default_banner_photo.jpg"
        )  # default banner image if None set.


class Job(models.Model):
    '''
    ### <br> Stores a list of different jobs/work role. <br><br>
    to be associated with Person and Media/Season/Episode 
    on the corresponding through table MediaCredit/SeasonCredit/EpisodeCredit 
    '''
    # Constant Jobs type whitelisted to record
    class JobType(models.TextChoices):
        """
            Act as whitelist to check against for the job allowed/interested to Save in Credits.
        """
        ACTOR = "Actor", "Actor"
        CREATOR = "Creator", "Creator"
        CO_DIRECTOR = "Co-Director", "Co-Director"
        CO_PRODUCER = "Co-Producer", "Co-Producer"
        DIRECTOR = "Director", "Director"
        EXECUTIVE_PRODUCER = "Executive Producer", "Executive Producer"
        FIRST_ASSIST_DIRECTOR = "First Assistant Director", "First Assistant Director"
        PRODUCER = "Producer", "Producer"
        WRITER = "Writer", "Writer"

    name = models.CharField(max_length=255, unique=True)
    # name = models.CharField(max_length=255, choices=JobType.choices, unique=True)  # e.g. "Director"
    slug = models.SlugField(unique=True, blank=True, editable=False)

    class Meta:
        db_table = "job"
        verbose_name = "Job"
        verbose_name_plural = "Jobs"
        ordering = ["name"]

    def __str__(self):
        return self.name

    def clean(self):
        if self.name not in self.JobType.choices:
            raise ValidationError({"name": "Not in JobType.choices"})

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)


# MediaCredit model is set into media_library/models.py to avoid circular import issues with Person model.
# it is a through model for the ManyToMany relationship between Media and Person,
# allowing to store additional information about the role of a person in a media entry.

# Keep as base abstract and add model credit for Media, Season & episode.
class BaseCredit(models.Model):
    """
        Abstract parent model to get the credits in media, season, episode <br>

        Link through between a Media instance and the people's cast/crew. <br>
        With extra information on the Person's role in the media.

        - person = models.ForeignKey on 'Person'
        - job = models.ForeignKey on 'Job'
        - character_name = charfield, only used for actors / job="Actor"

        related_mame = %(class)ss   for job & person so it dynamically gives reverse accesor via name class

    """
    person = models.ForeignKey('person.Person', on_delete=models.CASCADE, related_name='%(class)ss')
    job = models.ForeignKey("Job", on_delete=models.PROTECT, related_name="%(class)ss")
    character_name = models.CharField(max_length=255, blank=True)  # e.g. "Tony Stark"

    class Meta:
        abstract = True
        ordering = ["id"]


    def __str__(self):
        extra = f" as {self.character_name}" if self.character_name else ""
        # return f"{self.person} - {self.job}{extra} (media {self.media})"
        return f"{self.person} - {self.job}{extra}"

    def clean(self):
        # Guard rail for admin/forms only (bulk_create does not call clean()).
        if self.character_name and self.job.id and self.job.name != Job.JobType.ACTOR:
            raise ValidationError({"character_name": "Only actors have a character name."})


class MediaCredit(BaseCredit):
    """
    One person doing one job on one Media (a Movie or a Serie, season or episode). <br>
    allows Link through between a Media instance and the people's cast & crew. <br>
    - media = ForeignKey on 'Media'
    """

    media = models.ForeignKey("Media", on_delete=models.CASCADE, related_name="credits")

    class Meta(BaseCredit.Meta):
        db_table = "media_credit"
        verbose_name = "Media Credit"
        verbose_name_plural = "Media Credits"
        # ordering = ["id", "job"]
        constraints = [
            models.UniqueConstraint(
                fields=["media", "person", "job", "character_name"],
                name="uniq_media_person_job_character",
            )
        ]


class SeasonCredit(BaseCredit):
    """
    One person doing one job on one Season. <br>
    allows Link through between a Season's instance and the people's cast & crew. <br>
    - season = models.ForeignKey on 'Season'
    """

    season = models.ForeignKey("Season", on_delete=models.CASCADE, related_name="credits")

    class Meta(BaseCredit.Meta):
        db_table = "season_credit"
        verbose_name = "Season Credit"
        verbose_name_plural = "Season Credits"
        # ordering = ["id", "job"]
        constraints = [
            models.UniqueConstraint(
                fields=["season", "person", "job", "character_name"],
                name="uniq_season_person_job_character",
            )
        ]


class EpisodeCredit(BaseCredit):
    """
    One person doing one job on one Episode. <br>
    allows Link through between a Episode's instance and the people's cast & crew. <br>

    - episode = models.ForeignKey on 'Episode'
    """

    episode = models.ForeignKey("Episode", on_delete=models.CASCADE, related_name="credits")

    class Meta(BaseCredit.Meta):
        db_table = "episode_credit"
        verbose_name = "Episode Credit"
        verbose_name_plural = "Episode Credits"
        constraints = [
            models.UniqueConstraint(
                fields=["episode", "person", "job", "character_name"],
                name="uniq_episode_person_job_character",
            )
        ]


# When importing a new media

# extract the data. for media
# then onto movie_data.get('crew', '')
# have a preselection of interested Job to save,
# aka: director, first assist director, producer, exec producer,  writer,
