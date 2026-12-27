import traceback

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.core.cache import cache
from django.core.paginator import Paginator
from rest_framework.authentication import SessionAuthentication, BasicAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
# from rest_framework import viewsets
from rest_framework import generics, filters

from core.context import get_user_watchlist,  get_user_review
from core.permissions import IsAdminOrIsAuthenticatedReadOnly
from core.tools.paginator import page_window # Temporary placement for paginator design
from core.tools.wrappers import timer, num_queries
from core.throttle import AdminRateThrottle, UserBurstThrottle, UserSustainThrottle, UserDayThrottle
from rest_framework.throttling import AnonRateThrottle

# from .serializers import MediaListSerializer, MediaDetailSerializer
# models
from .models import Media, Season
from comment.models import Comment
from review.models import Review
from watchlist.models import WatchList
# forms
from comment.forms import CommentForm
from watchlist.forms import WatchListForm
from review.forms import ReviewForm


# def admin_check(user):
#     return user.is_superuser  # or user.is_staff for staff users


# class MovieViewSet(viewsets.ModelViewSet):
#     '''View to serialize Movie model'''
#     # authentication_classes = [SessionAuthentication, BasicAuthentication]
#     queryset = Movie.objects.all().order_by('-id')
#     serializer_class = MovieSerializer
#     permission_classes = [IsAdminOrIsAuthenticatedReadOnly]


# =============== API views ===================
# class MovieListView(generics.ListCreateAPIView):
#     # queryset = Movie.objects.all().order_by('-id')
#     queryset = Movie.objects.select_related().prefetch_related()

#     serializer_class = MovieListSerializer
#     permission_classes = [IsAdminOrIsAuthenticatedReadOnly]
#     filter_backends = [filters.SearchFilter, filters.OrderingFilter]
#     search_fields = ['title', "genre"]
#     ordering_fields = ['release_date', "vote_average"]
#     throttle_classes = [
#         AnonRateThrottle,
#         AdminRateThrottle,
#         UserBurstThrottle,
#         UserSustainThrottle,
#         UserDayThrottle,
#     ]


# class MovieDetailView(generics.RetrieveUpdateDestroyAPIView):
#     queryset = Movie.objects.all()
#     serializer_class = MovieDetailSerializer
#     permission_classes = [IsAdminOrIsAuthenticatedReadOnly]
#     throttle_classes = [
#         AnonRateThrottle,
#         AdminRateThrottle,
#         UserBurstThrottle,
#         UserSustainThrottle,
#         UserDayThrottle,
#     ]

# ======= Regular template views ==================
@timer
@num_queries
def media_list(request, media_type):
    '''retrieve the movies from newer to older and display them in the template
    page's goal is to display up to 24 content pieces per page
    '''

    SORT_BY = None
    base_url = f'/media_library/{media_type}'

    list_media_cards = [] # list to hold the content (movies, series)
    user_watchlist = set()
    user_reviews = set()
    list_media_ids = set() # to track the media ids being displayed and correlate with user data, to avoid larger queries.
    cache_key = None

    # pre select only the Media's fields necessary to optimize the query 
    # and avoid loading all fields from the model
    MEDIA_FIELDS = [
        "id",
        "title",
        # "genre",
        "release_date",
        "popularity",
        "vote_average",
        "vote_count",
        "poster_images",
        "slug",
        "media_type",
        # for the media popup card
        "production",
        "origin_country",
        "status"
    ]

    # setting values for the sorting-by feature
    # allow to reorder the List of media by different sorting selection,
    # and keep the selection when user change page. 
    SORT_BY = (
        # ('display name', 'django field')
        ('first added', 'id'),
        ('last added', '-id'),
        ('A-z title', 'title'), 
        ('Z-a title', '-title'),
        ('newest first', '-release_date'), 
        ('oldest first', 'release_date'),
        ('least popular', 'popularity'),
        ('most popular', '-popularity'),
        ('least voted', 'vote_count'),
        ('most voted', '-vote_count'),
        ('lowest rating', 'vote_average'),
        ('highest rating', '-vote_average'),

        # order by length later? must remove null values.
        # ('longest', '-movie__length' or '-serie__length'),
        # ('shortest', 'movie__length' or 'serie__length')
    )

    try:
        if Media:
            # ========== Getting the current Url query parameter  ==============
            query_params = request.GET.copy()
            print(f"-- Query params: {query_params}\n")  # Debug print

            # Remove the 'page' parameter to avoid pagination issues
            if 'page' in query_params:
                query_params.pop('page')
            # keep the query parameter in the url for pagination system (via Htmx)
            query_pagin_url = query_params.urlencode()

            sel_order = '-id' # default selection order / first reach of the list page
            # if user select a sort-by option, update the selection order for the query
            if 'order_by' in query_params:
                sel_order = query_params.get('order_by')
            print(f"selected order: {sel_order}")
            # send the url parameters for sort-by, to keep the selection when user change page
            query_sort_url = query_params.urlencode() 

            if media_type == 'movies':
                media = (
                    Media.objects.filter(media_type="movie")
                    .only(*MEDIA_FIELDS)
                    .exclude(is_active=False)
                    .exclude(release_date__isnull=True)
                    .exclude(movie__length__range=(1, 45))  
                    .prefetch_related("genres")  # Prefetch genres for movies
                    # how to remove them with media as they are in the child model Movie
                )

            elif media_type == 'series':
                media = (
                    Media.objects.filter(media_type='serie').only(*MEDIA_FIELDS)
                    .exclude(is_active=False)
                    .exclude(release_date__isnull=True)
                    .prefetch_related("genres")  # Prefetch genres for series
                )

            elif media_type == "documentaries":
                # Check in Media if genre contains 'documentary' then load them for templating
                # Have to update the query once genre field remove
                # call directly by genre model? media_genres ? 
                media = (
                    Media.objects.filter(genre__icontains="documentary")
                    .only(*MEDIA_FIELDS)
                    .exclude(release_date__isnull=True)
                    .exclude(is_active=False)
                    .prefetch_related("genres")  # Prefetch genres of media

                )

            elif media_type == "short-films":
                # Check if they are short Movies under 45 minutes
                media = (
                    Media.objects.filter(media_type='movie', movie__length__range=(0, 44))
                    .only(*MEDIA_FIELDS)
                    .exclude(release_date__isnull=True)
                    .exclude(is_active=False)
                    .prefetch_related("genres")  # Prefetch genres
                )  # length between 0 and 45 minutes

            elif media_type == "animes":
                # Check if they are Anime Movies and Series
                # Have to update the query once genre field remove
                # call directly by genre model? media_genres ? 
                media = (
                    Media.objects.filter(genres__name__icontains="Animation")
                    .only(*MEDIA_FIELDS)
                    .exclude(release_date__isnull=True)
                    .exclude(is_active=False)
                    .prefetch_related("genres")  # Prefetch genres
                )

            media = media.order_by(sel_order)

            # -- paginates over the pre loaded query --
            paginator = Paginator(media, 24)
            # Get the current page number from the GET request
            page = request.GET.get('page')
            page_obj = paginator.get_page(page)
            print(f"\n-- {page_obj} --\n")

            # -- Set or create Cache for list media with media_type, page, sort-by --
            page_num = page_obj.number

            # if page_num < 15:
            cache_key = f"media_list_{media_type}_{sel_order}_p{page_num}"
            list_media = cache.get(cache_key)

            # If caching is empty for page < 15 , then set it with the media_cards requested
            if list_media is None:
                print(f"\nNo cache set up for {media_type} p.{page_num}")

                for item in page_obj:
                    # print(f"is_released:{item.is_released}")
                    list_media_cards.append({
                        "id": item.pk, 
                        "title": item.title,
                        # below will be use to display the year on the media_card
                        "render_genres": item.render_genres(), 
                        "render_vote_average": item.render_vote_average(),
                        "vote_count": item.vote_count, 
                        "render_poster": item.render_poster(),
                        "slug": item.slug,
                        "type": item.media_type,
                        "is_released": item.is_released,
                        # for media popup/modal card
                        "release_date": item.release_date,
                        "render_production": item.render_production(),
                        "render_origin_country": item.render_origin_country(),
                        "status": item.status,
                        })

                if page_num <= 15:
                    print(f"** Setting up Cache for {cache_key}: **")

                if page_num <= 5:
                    cache.set(key=cache_key, value=list_media_cards, timeout=3600)
                elif page_num > 5 and page_num <= 10:
                    cache.set(key=cache_key, value=list_media_cards, timeout=600)
                elif page_num > 10 and page_num <= 15:
                    cache.set(key=cache_key, value=list_media_cards, timeout=300)

                # Prooful, even if cache fail to load for some reason, data from list_media_cards used
                list_media = (
                    cache.get(cache_key)
                    if cache.get(cache_key) != None
                    else list_media_cards
                )

            else:
                print(f'Cache already set up, key: {cache_key}')

            print(f'list_media: {list_media[0:1]}')

            # present the watchlist and review form in the modal,
            #  when not logged in, will display a message to invite user to register/log in
            watchlist_form = WatchListForm() 
            review_form = ReviewForm() 

            context = {
                'page_obj' : page_obj,
                'sort_by': SORT_BY, # the list of sorting-by option
                # send the url parameters for pagination and sort-by feat.
                'query_pagin_url': query_pagin_url, 
                'query_sort_url': query_sort_url, 
                'current_order': sel_order,
                'base_url': base_url,
                'list_media': list_media,
                "media_type": media_type.capitalize(),

                # the forms
                'watchlist_form': watchlist_form,
                'review_form': review_form,
                }

            # Temporary placement for paginator design
            context["desktop_pages"] = page_window(
                page_obj.number, # current page number
                page_obj.paginator.num_pages, # total amount of pages
                size=5 # amount of buttons to display around current page
            )

            context["mobile_pages"] = page_window(
                page_obj.number,
                page_obj.paginator.num_pages,
                size=2
            )

            if request.user.is_authenticated:
                # Collect the media ids to check if user has watchlist or reviews
                list_media_ids.update(media["id"] for media in list_media)
                print(f"\n --length media: {len(list_media_ids)}\n")

                # Retrieve the ids that are with the request.user watchlist and reviews.
                user_watchlist = get_user_watchlist(request.user.pk, media_ids=list_media_ids)
                user_reviews = get_user_review(request.user.pk, media_ids=list_media_ids)

                context.update(
                    {
                        'user_reviews': user_reviews,
                        'user_watchlist': user_watchlist,
                    }
                )

            # If user select a sort-by or page parameter, create a request with HTMX
            if request.headers.get('HX-request'):
                print("\n -- HTMX request detected - returning partial list --")
                return render(request, 'partials/media_grid.html', context=context)

            return render(request, 'media_library/list_media.html', context=context)

        else:
            messages.error(request, 'Error, or No media found in the database.')
            return redirect('main:home')

    except Exception as e:
        messages.error(request, "the page seems to experience some issue, please try again later")
        print(f" error :\n{e}")
        traceback.print_exc()

        return redirect('main:home')


@timer
@num_queries
def media_detail(request, slug):
    '''
    - get the media object from the database using the pk parameter in the URL request.
    \n
    - Check if logged user has a watchlist or like entry with this Media
    - add the comment form and list entries with reference to that Media. 
    '''
    print(f"\n-- media_detail view called with slug: {slug} --\n")
    # Organise credits by job
    credit_roles = {
        "movie": {
            "Director": "Director",
            "Co-Director": "Co-Director",
            "First Assistant Director": "First Assistant Director",
            "Producer": "Producer",
            "Co-Producer": "Co-Producer",
            "Writer": "Writer",
        },
        "serie": {
            "Creator": "Creator",
            "Producer": "Producer",
        }
    }
    # Fetch the media and it's related model for extra fields
    try:
        media = (
            Media.objects.select_related("movie", "serie")
            .prefetch_related("serie__seasons", )  # Prefetch seasons for series
            .prefetch_related("comments")  # Prefetch comments for media
            .prefetch_related("genres")
            .prefetch_related("people")
            
            .get(slug=slug)
        )

        if not media:
            messages.error(request, "No Media found in the database with this title")
            print(f"Media model not found in the database. Should not happen..")
            return redirect('main:home')

        # Extra credits from the media // Need to reattach to first query But will it optimize?
        credits = media.credits.select_related("person", "job")
        # use Prefetch() instead ?

        # get the comments related to the media
        # comments = media.comments.all().order_by('-created_at')
        comments = media.comments.all()
        print(f"\nNumber of comments: {(comments.count())}")

        watchlist_form = WatchListForm() # open modal form When user click icon btn
        review_form = ReviewForm() # same as above
        comment_form = CommentForm() # present the Comment block form

        context = {
            'media': media,
            'genres': media.render_genres(),
            'comments': comments,
            'form': comment_form,
            'watchlist_form': watchlist_form,
            'review_form': review_form,
            }

        # get the existing role for the media_type (Movie or serie)
        roles = credit_roles.get(media.media_type, {})

        credit_groups = []
        # credit_groups_dict = {}
        for job_name, label in roles.items():
            # Retrieve all people associated with the current job
            people = [
                # credit.person
                credit.person
                for credit in credits
                if credit.job.name == job_name
            ]
            # credit_groups_dict[label] = people

            credit_groups.append({
                    "label": label,
                    "people": people,
                })

        context["credit_groups"] = credit_groups
        print(f"the credits group:\n{[i for i in context['credit_groups']]}")

        # Prepare part if the media requested is a serie or movie
        # load different content
        if media.media_type == 'movie':
            print("Media type: Movie\n\n")

            # Select the cast
            casting = [
                (c.person, c.character_name)
                for c in credits
                if c.job.name == "Actor"
            ]
            context["casting"] = casting
            context['length'] = media.movie.render_length()

        # if it is a serie - preload the season data and episode
        elif media.media_type == 'serie':
            print("Media type: Serie")
            main_cast = None
            avg_episode_length = 'N/a'

            context['serie'] = media.serie

            # load the seasons also all credits related
            seasons = media.serie.seasons.all() # .prefetch_related("person", "job")
            # Show the cast of season 1 as main casting of the serie to display
            for season in seasons:
                if season.season_number == 1:
                    # fetch only the credit of season 1 at the moment.
                    # ---- **  fetch with prefetch the new related SeasonCredit model ** -----
                    season_credits = season.credits.prefetch_related('person', 'job')
                    print(season_credits)

                    avg_episode_length = season.render_avg_episode_length()
                    main_cast = [
                        (c.person, c.character_name)
                        for c in season_credits
                        if c.job.name == "Actor"
                    ]
                    # avg length create a new query, maybe can optimize
                    break

            context['casting'] = main_cast
            context['seasons'] = seasons
            context['length'] = avg_episode_length

        # display the Comment form if user is connected
        if request.user.is_authenticated:
            # Get the user's watchlist content (media)
            # add in a Set() even if a single Id is passed, to avoid query error
            media_id = set()
            media_id.add(media.pk)

            # -------- Check if the user media exist in the watchlist/review of current user --------
            user_watchlist = get_user_watchlist(request.user, media_ids=media_id)
            user_reviews = get_user_review(request.user, media_ids=media_id)

            # here allow to post a comment for logged users.
            comment_form = CommentForm(request.POST or None) 

            print(f"\nMedia In watchlist :{len(user_watchlist)}") # debug print

            context.update(
                {
                    'form': comment_form,
                    'user_watchlist': user_watchlist,
                    'user_reviews': user_reviews,
                }
            )

        return render(request,'media_library/detail_media.html', context=context)

    except Exception as e:
        print('\n', traceback.format_exc() ,'\n')
        messages.error(
            request,
            "the media requested does not exist or the page experiences some issue,"
            " please try again later",
        )
        print(f" error :{e}")
        return redirect('main:home')


@timer
@num_queries
def load_season_data(request, season_id):
    '''
    Will pass the season data being requested via HTMX.
    Prevent detail_serie view from overloading too much content at once in the DOM.
    '''
    # get the correct season from the id passed on the parameters
    season = Season.objects.get(id=season_id)
    print(f"seasons: {season}")
    
    # get the data and episodes from it
    episodes_content = season.episodes.all()

    # episode_content = Episode.objects.filter(season_id=season_id).only(
    #     "title", "number", "overview", "release_date", "v"
    # )
    print(f" season_content: {episodes_content} \n")

    episode_card = []

    for item in episodes_content:
        episode_card.append({
            # "id": item.pk, 
            "title": item.title,
            "number": item.episode_number,
            "overview": item.overview,
            'release_date': item.render_release_date(),
            "length": item.render_length(), 
            # "vote_avg": item.render_vote_average(), 
            # "vote_count": item.vote_count, 
            "banner": item.render_banner(),
            # "slug": item.slug,
            })

    context = {
        'episode_card': episode_card,
        'season': season,
    }

    return render(request, 'media_library/partials/season_content.html', context=context )
