from django.db import models
from django.contrib.postgres.fields import ArrayField
from django.templatetags.static import static

from django.core.validators import MinValueValidator, MaxValueValidator

from core.models import BaseModel


# Create your models here.
class Person(BaseModel):
    ''' Represent a person's instance appearing in any Media <br><br>
    
    - This model inherits from 
        Link representation through reverse accessor eg:
        - person.MediaCredit.media.all()
        - person.SeasonCredit.media.all()
        - person.EpisodeCredit.media.all()
    '''
    
    class Gender(models.IntegerChoices):
        NOT_SET = 0, "Not specified"
        FEMALE = 1, "Female"
        MALE = 2, "Male"
        NON_BINARY = 3, "Non-binary"

    # external IDs for cross-referencing
    tmdb_id = models.IntegerField(unique=True, null=True, blank=True)
    imdb_id = models.CharField(max_length=20, unique=True, null=True, blank=True)

    full_name = models.CharField(max_length=200)
    # slug = models.SlugField(unique=True)
    profile_images = ArrayField(
        models.CharField(max_length=255), default=list, blank=True
    )

    bio = models.TextField(blank=True, max_length=2500)
    gender = models.PositiveSmallIntegerField(
        null=False,
        choices=Gender.choices,
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(3)],
    )
    birth_date = models.DateField(blank=True, null=True)
    death_date = models.DateField(null=True, blank=True)
    birth_place = models.CharField(max_length=255, blank=True, null=True)
    popularity = models.FloatField(null=True, blank=True)
    details_fetched = models.BooleanField(default=False, null=True)
    # Use to check if person instance an a detail api done to fill their data.

    class Meta:
        db_table = "person"
        verbose_name = "Person"
        verbose_name_plural = "People"
        ordering = ["full_name"]

    def __str__(self):
        return self.full_name

    def render_photo(self):
        """TMDB profile url (w185), or the default user picture."""
        if self.profile_images:
            return f"https://image.tmdb.org/t/p/w185{self.profile_images[0]}"
        return static("images/default_user_pic.png")

    def render_age(self):
        """Return the age of the person, or 'N/a' if not available."""
        from datetime import date

        if self.birth_date:
            today = date.today()
            age = today.year - self.birth_date.year - (
                (today.month, today.day) < (self.birth_date.month, self.birth_date.day)
            )
            return age
        return ""

    def render_country(self):
        """Return the country of birth, or 'Unknown' if not available."""
        # birth_place is a string that may contain the city and country, e.g., "Los Angeles, California, USA"
        # get the last word after the last comma, which is usually the country
        if self.birth_place:
            parts = self.birth_place.split(",")
            country = parts[-1].strip()  # Get the last part and strip whitespace
            return country if country else ""
        return ""

# extra images are set as so in TMDB persons' images :
#   "images": {
# "profiles": [
#   {
# "aspect_ratio": 0.667,
# "height": 721,
# "iso_3166_1": null,
# "iso_639_1": null,
# "file_path": "/ajNaPmXVVMJFg9GWmu6MJzTaXdV.jpg",
# "vote_average": 4.976,
# "vote_count": 121,
# "width": 481
#   },




