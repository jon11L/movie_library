// Create arrow button to scroll for the overflow on seasons buttons.
function nextSeasons(container, scrollDistance){
    container.scrollBy({ top: scrollDistance, behavior: "smooth"})
}


function previousSeasons(container, scrollDistance){
    container.scrollBy({ top: -scrollDistance, behavior: "smooth"})
}

// ======= Scrolling arrow navig system =========
function updateSeasonArrows(wrapper) {
    const scroller = wrapper.querySelector('.list-seasons');
    const topBtn  = wrapper.querySelector('.season-arrow--top');
    const bottomBtn = wrapper.querySelector('.season-arrow--bottom');
    // explaination of the logic: if there is no overflow, hide both arrows.
    //  If there is overflow, hide top arrow if at start, hide bottom arrow if at end, show both otherwise.

    // Check if the content overflows vertically
    const hasOverflow = scroller.scrollHeight > scroller.clientHeight;
    if (!hasOverflow) {
        topBtn.classList.add('season-arrow--hidden');
        bottomBtn.classList.add('season-arrow--hidden');
        return;
    }

    // +/- 1px tolerance for subpixel rounding
    const atStart = scroller.scrollTop <= 5;
    const atEnd = scroller.scrollTop + scroller.clientHeight >= scroller.scrollHeight - 1;

    topBtn.classList.toggle('season-arrow--hidden', atStart);
    bottomBtn.classList.toggle('season-arrow--hidden', atEnd);
}


document.addEventListener('DOMContentLoaded', () => {
    const wrapper = document.querySelector('.season-scroll-wrapper');
    if (!wrapper) return;

    const scroller = wrapper.querySelector('.list-seasons');

    // Initial state
    updateSeasonArrows(wrapper);
    // Update on scroll
    scroller.addEventListener('scroll', () => updateSeasonArrows(wrapper));

    // Update on resize (e.g. screen resize, responsive breakpoint changes)
    const ro = new ResizeObserver(() => updateSeasonArrows(wrapper));
    ro.observe(scroller);
});


//  will store previous opened season data avoiding more queries // cache system
const seasonCache = new Map();
let activeSeasonId = null;

// =========    Display the seasons Trailers and episodes when clicked    =========
document.addEventListener("click", function (event) {
    const button = event.target.closest('.season-button');
    if (!button) return;
    
    // const seasonButtons = document.querySelectorAll('.season-button');
    const seasonId = button.dataset.seasonId
    console.log(` Season '${seasonId}' clicked.`)
    const seasonContent = document.getElementById('season-content');

    if (!seasonContent) return;

    // CASE 1: Click the currently active season -> close it / prevent Htmx to run
    if (activeSeasonId === seasonId) {
        console.log(` Season '${seasonId}' already active, closing it.`)

        button.classList.remove('active');
        seasonContent.style.display = 'none';
        activeSeasonId = null;

        // Prevent HTMX from making another request
        event.preventDefault();
        event.stopPropagation();
        return;
    }


    // Remove active class from all season buttons
    document.querySelectorAll('.season-button').forEach(btn => {
        btn.classList.remove('active');
    });

    // Activate clicked season
    button.classList.add('active');
    activeSeasonId = seasonId;

    // CASE 2: Season already fetched -> display cached content
    if (seasonCache.has(seasonId)) {
        console.log(` Season '${seasonId}' was already fetched.`)
        seasonContent.innerHTML = seasonCache.get(seasonId);
        seasonContent.style.display = '';

        // Prevent unnecessary HTMX request
        event.preventDefault();
        event.stopPropagation();
        return;
    }

    // CASE 3: First click -> allow HTMX to fetch the season
    seasonContent.style.display = '';
}, true);


document.addEventListener('htmx:beforeRequest', function (event) {
    const button = event.detail.elt.closest('.season-button');
    if (!button) return;
    
    const seasonId = button.dataset.seasonId;
    console.log(` Before htmx request on Season '${seasonId}' .`)
    
    // Never fetch an already cached season
    if (seasonCache.has(seasonId)) {
        console.log(` season '${seasonId}' cached.`)
        event.preventDefault();
        event.stopPropagation();

    }
});


// ------------- Save fetched season content --------------
document.addEventListener('htmx:afterSwap', function (event) {

    // const button = event.detail.elt.closest('.season-button');
    const button = document.querySelector(
        `.season-button.active`
    );
    if (!button) return;
    
    const seasonId = button.dataset.seasonId;
    console.log(` after htmx swap on Season '${seasonId}' .`)

    const seasonContent = document.querySelector('#season-content');

    // Save fetched HTML for future use
    seasonCache.set(seasonId, seasonContent.innerHTML);
});