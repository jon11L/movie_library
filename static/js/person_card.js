document.addEventListener('DOMContentLoaded', () => {
    console.log('Building the people cards.')
    const preview = document.getElementById('personPreview');
    if (!preview) return;

    // 1. GET HTML ELEMENTS
    const previewImage = document.getElementById('previewImage');
    const previewName = document.getElementById('previewName');
    const previewAge = document.getElementById('previewAge');
    const previewCountry = document.getElementById('previewCountry');
    const previewDescription = document.getElementById('previewDescription');
    const previewLink = document.getElementById('previewLink');

    const triggers = document.querySelectorAll('.person-preview-trigger');

    // 2. VARIABLES
    let showTimer = null; // Timer before displaying a card
    let hideTimer = null; // Timer before hiding a card
    let fadeOutTimer = null; // Timer before hiding a card

    // Keep track of which person is currently displayed
    let currentTrigger = null;
    // True when the user has clicked to pin the card.
    let isPinned = false;

    // Detect whether the device supports hover
    const hasHover = window.matchMedia('(hover: hover) and (pointer: fine)').matches;

    // 3. Make sure the card starts hidden
    preview.classList.remove('active', 'is-hovered', 'is-pinned');


    function positionPreview(trigger) {
        const rect = trigger.getBoundingClientRect();

        // The card uses position: absolute, so we need document
        // coordinates rather than viewport coordinates.
        const scrollX = window.scrollX;
        const scrollY = window.scrollY;
        const gap = 32; // 2rem, assuming a 16px root font size.

        let top = rect.top + scrollY - preview.offsetHeight - gap;
        let left = rect.left + scrollX
            + (rect.width / 2)
            - (preview.offsetWidth / 2);

        // If there isn't enough room above the person,
        // place the card below them instead.
        if (top < scrollY + 10) {
            top = rect.bottom + scrollY + gap;
        }

        // Keep the card inside the visible horizontal area.
        left = Math.max(
            scrollX + 10,
            Math.min(left, scrollX + window.innerWidth - preview.offsetWidth - 10)
        );

        preview.style.top = `${top}px`;
        preview.style.left = `${left}px`;
    }


    function clearTimers () {
        clearTimeout(showTimer);
        clearTimeout(hideTimer);
        clearTimeout(fadeOutTimer);
        showTimer = null;
        hideTimer = null;
    }


    // 5. DISPLAY PREVIEW
    function showPreview(trigger,  interaction = 'hover') {
        console.log('Show preview of a person.')
        clearTimers();
        preview.classList.add('fade-in');

        // Remember which person is currently displayed
        currentTrigger = trigger;

        preview.classList.remove('is-hovered', 'is-pinned', 'fade-out');

        // Add the appropriate state
        if (interaction === 'click') {
            console.log('Show preview is clicked/pinned.')
            preview.classList.add('is-pinned');
        } else {
            console.log('Show preview is hovered.')
            preview.classList.add('is-hovered');
        }

        // Populate div -- card
        previewName.textContent = trigger.dataset.name;
        previewAge.textContent = trigger.dataset.age;
        previewCountry.textContent = trigger.dataset.country;
        previewImage.src = trigger.dataset.image;
        previewDescription.textContent = trigger.dataset.description;
        previewLink.href = trigger.dataset.url;

        preview.classList.add('active');

        positionPreview(trigger);
    }

    // Close person card /preview
    function hidePreview(timer=400) {
        // clearTimeout(showTimer);
        clearTimers();
        console.log('hiding the person preview.')
        // preview.classList.remove('fade-in');

        preview.classList.add('fade-out');
        // fadeOutTimer= setTimeout(() => {
        // }, timer);
        
        hideTimer = setTimeout(() => {
            preview.classList.remove('active', 'is-hovered', 'is-pinned', 'fade-out', 'fade-in');
            currentTrigger = null;
        }, timer);
    }


    function scheduleHide() {
        // clearTimeout(hideTimer);
        // Don't close a pinned card just because the pointer
        // leaves its trigger or the preview itself.
        if (isPinned) return;
        preview.classList.remove('fade-in');

        hideTimer = setTimeout(() => {
            hidePreview();
        }, 450);
    }


    if (hasHover) {
        triggers.forEach(trigger => {
            console.log('Over a person')

            // Mouse enters a person element
            trigger.addEventListener('mouseenter', () => {

                // Don't replace a card that has been pinned by clicking
                if (preview.classList.contains('is-pinned')) return;
                clearTimers();

                // Wait 500ms before showing the preview
                showTimer = setTimeout(() => {
                    showPreview(trigger, 'hover');
                }, 500);
            });

            // Mouse leaves a person element
            trigger.addEventListener('mouseleave', () => {
                // If pinned, mouseleave does nothing
                if (preview.classList.contains('is-pinned')) return;
                // clearTimeout(showTimer);
                scheduleHide();
            });
        });

        // Mouse enters the floating card
        preview.addEventListener('mouseenter', () => {
            // Cancel closing timer so the user can interact with the card
            clearTimers();
            // preview.classList.add('fade-in');
            preview.classList.remove('fade-out');
        });

        // Mouse leaves the floating card
        preview.addEventListener('mouseleave', () => {
            if (preview.classList.contains('is-pinned')) return;
                scheduleHide();
        });
    }


    // 8. CLICK / TOUCH INTERACTION
    triggers.forEach(trigger => {
        trigger.addEventListener('click', (event) => {

            // On desktop, allow normal hover behaviour.
            // Click is used to pin the card.
            event.preventDefault();

            // Clicking the currently displayed person toggles the card closed
            if (
                currentTrigger === trigger &&
                preview.classList.contains('active')
            ) {
                // console.log('hiding the person preview.')
                hidePreview(150);
                return;
            }

            // Display and pin the selected person's card
            showPreview(trigger, 'click');
        });

    });


    // ==========================================
    // 9. CLICK OUTSIDE
    document.addEventListener('click', (event) => {
        const clickedTrigger = event.target.closest('.person-preview-trigger');
        // If click happened inside the preview or on a person element,
        // don't close it here.
        // Clicking a person is handled by that person's click handler.
        if (clickedTrigger) return;
        // Clicking inside the preview should not close it.
        if (preview.contains(event.target)) return;

        // Otherwise close the card
        scheduleHide();
        // hidePreview();
    });


    // --------------------------------------------------
    // KEEP THE CARD ATTACHED TO ITS PERSON WHEN SCROLLING
    window.addEventListener('scroll', () => {
        if (activeTrigger) {
            positionPreview(activeTrigger);
        }
    });

    // Also reposition if the browser window changes size.
    window.addEventListener('resize', () => {
        if (activeTrigger) {
            positionPreview(activeTrigger);
        }
    });


});
