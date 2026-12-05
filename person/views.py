from django.contrib import messages
from django.shortcuts import render, redirect

from core.tools.wrappers import timer, num_queries

from .models import Person

@timer
@num_queries
def details_person(request, slug):
    '''
    - get the media object from the database using the pk parameter in the URL request.
    \n
    - Check if logged user has a watchlist or like entry with this Media
    - add the comment form and list entries with reference to that Media. 
    '''
    print(f"\n-- media_detail view called with slug: {slug} --\n")
    try:
        if Person:
            # Fetch the media and it's related model for extra fields
            person = (
                Person.objects.prefetch_related("mediacredits")
                # .prefetch_related("comments")  # Prefetch comments for media
                # .prefetch_related("genres")
                # .select_related('media')
                .get(slug=slug)
            )

            # There must add Season and episode and collect it togethet / get the serie from it.
            appears_on = (
                person.mediacredits.all()
                .select_related("media", "job")
                .order_by("-media__popularity")
            )

            # should get and add Tv shows they appear on
            # need to keep distinct series to list  
            appears_on_show = (
                person.seasoncredits.all()
                .select_related("season__serie", "job")
                .order_by("-season__serie__popularity")
            )

            count = appears_on.count()
            count_show = appears_on_show.count()
            top_10 = appears_on.order_by("-media__release_date")[:10]
            top_10_show = appears_on_show.order_by("-season__serie__first_air_date")[:10]
            print(f"Person: {person.full_name} appears on {count} media entries.")
            print(f"Media entries: {[entry.media.title for entry in top_10[:2]]} ...")

            context = {
                'person': person,
                'appears_on': appears_on,
                'appears_on_show': appears_on_show,
                'top_10': top_10,
                'top_10_show': top_10_show,
                'count': count,
                'count_show': count_show,
                }

            return render(request,'person/detail_person.html', context=context)

        else:
            messages.error(request, "No Person found in the database")
            print(f"Person model not found in the database.")
            return redirect('movie:list_movie')

    except Exception as e:
        messages.error(
            request,
            "the person requested does not exist or the page experiences some issue,"
            " please try again later",
        )
        print(f" error :{e}")
        return redirect('main:home')
