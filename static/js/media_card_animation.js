function animateCards() {
    console.log(`Load media animation Hover`)

    let hoverTimer = null;
    const CARD = '.media-grid .media-card, .carousel-card .media-card';


    // Clear any possible active/hovered cards at start.
    const clearCards = document.querySelectorAll(`${CARD}.is-active`);
    clearCards.forEach(card => {
        card.classList.remove('is-active', 'is-hovered');
        console.log('removing is-active/is-hovered class from any cards.')
    });

    // true on mouse/trackpad devices, false on touch-only devices
    const canHover = window.matchMedia('(hover: hover) and (pointer: fine)');


    // function clearCardHoverState(card) {
    //     if (card.classList.contains('is-hovered')) {
    //         console.log(`remove cls attr: is-hovered`);
    //         card.classList.remove('is-hovered');
    //     }
    // }

    // function clearCardActiveState(card) {
    //     if (card.classList.contains('is-active')) {
    //         console.log(`remove cls attr: is-active`);
    //         card.classList.remove('is-active');
    //     }
    // }


    document.addEventListener('mouseover', (e) => {
        if (!canHover.matches) return;  // ignore emulated mouse events on touch

        const card = e.target.closest(CARD);
        if (!card || card.contains(e.relatedTarget)) return;

        clearTimeout(hoverTimer);
        card.classList.add('is-hovered');
        console.log(`mouse hover in, adding attr: is-hovered`)
    });

    
    // Mouse out od the media card
    document.addEventListener('mouseout', (e) => {
        const card = e.target.closest(CARD);
        if (!card || card.contains(e.relatedTarget)) return;
        
        // Don't remove hover/active state if card is active
        if (card.classList.contains('is-active')) return; 
        
        if (card.classList.contains('is-hovered') && !card.classList.contains('is-active')) {
            clearTimeout(hoverTimer);
            console.log(`remove cls attr: is-hovered`);
            card.classList.remove('is-hovered');
            }

        // clearTimeout(hoverTimer);
        // card.classList.remove('is-hovered', 'is-active');
        // console.log(`remove cls attr: is-active & is-hovered`)
    });


    // Click: mobile support + 2nd-step focus on desktop
    document.addEventListener('click', (e) => {
        const current_card = e.target.closest(CARD);
        
        // if a link clicked clear the added class 
        if (e.target.closest('a')) {
            current_card.classList.remove('is-active', 'is-hovered');
            console.log('link clicked.');
            return;
        }

        if (current_card) {
            // Check if any card has is-active class, if yes remove it.
            if (e.target.closest('.media-info-logo')) {
                console.log('media-info clicked.');
                return;
            }
        }

        // Remove any previous active card
        const activeCard = document.querySelectorAll(`${CARD}.is-active`);
        activeCard.forEach(card => {
            if (card && card !== current_card && card.classList.contains('is-active')) {
                card.classList.remove('is-active', 'is-hovered');
                console.log('removing is-active/is-hovered class from any cards.');
                console.log('Removing active card:', card)
            }
        });

        // clicked outside of any card, remove active/hovered state from all cards
        if (!current_card) {
            // console.log('clicked on No card')
            // card.classList.remove('is-active', 'is-hovered');
            // Check if any card has is-active class, if yes remove it.
            return;
        }


        if (current_card.classList.contains('is-hovered')) {
            if (current_card.classList.contains('is-active')) {
                console.log(`class contains: is-active cls attr -- Removing attr.`);
                current_card.classList.remove('is-active');
            } else {
                clearTimeout(hoverTimer);
                hoverTimer = setTimeout(() => current_card.classList.add('is-active'), 250);
                console.log(`adding cls attr: is-active`);
            }

        } else {
            clearTimeout(hoverTimer);
            hoverTimer = setTimeout(() => current_card.classList.add('is-hovered'), 100);
            console.log(`adding cls attr: is-hovered`);
        }
    });
    
};


// Clear any active/hovered card when leaving the page
window.addEventListener('pagehide', () => {
    const cards = document.querySelectorAll(
        '.media-grid .media-card, .carousel-card .media-card'
    );

    cards.forEach(card => {
        card.classList.remove('is-active', 'is-hovered');
    });
});

document.addEventListener('DOMContentLoaded', animateCards);