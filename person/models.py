from django.db import models
from django.contrib.postgres.fields import ArrayField
from django.templatetags.static import static

# Create your models here.

class Person(models.Model):
    ''' Represent a person's instance appearing in any Media'''
    # external IDs for cross-referencing
    tmdb_id = models.IntegerField(unique=True, null=True, blank=True)
    imdb_id = models.CharField(max_length=20, unique=True, null=True, blank=True)

    full_name = models.CharField(max_length=200)
    slug = models.SlugField(unique=True)
    photo = ArrayField(
        models.CharField(max_length=255), default=list, blank=True
    )
    bio = models.TextField(blank=True)
    # known_for_department = models.CharField(max_length=50, blank=True, default="")
    birth_date = models.DateField(blank=True, null=True)
    death_date = models.DateField(null=True, blank=True)
    birth_place = models.CharField(max_length=200, blank=True)
    nationality = models.CharField(max_length=100, blank=True)
    popularity = models.FloatField(null=True, blank=True)


    class Meta:
        db_table = "person"
        verbose_name = "Person"
        verbose_name_plural = "People"
        ordering = ["full_name"]

    def __str__(self):
        return self.full_name

    def render_photo(self):
        """TMDB profile url (w185), or the default user picture."""
        if self.photo:
            return f"https://image.tmdb.org/t/p/w185{self.photo}"
        return static("images/default_user_pic.png")

