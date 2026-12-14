document.addEventListener('DOMContentLoaded', () => {

    const preview = document.getElementById('personPreview');
    const previewImage = document.getElementById('previewImage');
    const previewName = document.getElementById('previewName');
    const previewAge = document.getElementById('previewAge');
    const previewCountry = document.getElementById('previewCountry');
    const previewDescription = document.getElementById('previewDescription');
    const previewLink = document.getElementById('previewLink');

    const triggers = document.querySelectorAll('.person-preview-trigger');

    let showTimer;
    let hideTimer;

    function showPreview(trigger) {

        clearTimeout(hideTimer);
        preview.classList.remove('fade-out');


        previewName.textContent = trigger.dataset.name;
        previewAge.textContent = trigger.dataset.age;
        previewCountry.textContent = trigger.dataset.country;
        previewImage.src = trigger.dataset.image;
        previewDescription.textContent = trigger.dataset.description;
        previewLink.href = trigger.dataset.url;

        const rect = trigger.getBoundingClientRect();

        preview.style.display = 'block';

        // Position above the trigger
        let top = rect.top - preview.offsetHeight - 10;
        let left = rect.left + rect.width / 2 - preview.offsetWidth / 2;

        // Keep within viewport
        left = Math.max(10, Math.min(left, window.innerWidth - preview.offsetWidth - 10));

        // If insufficient space above, display below
        if (top < 10) {
            top = rect.bottom + 10;
        }

        preview.style.top = `${top}px`;
        preview.style.left = `${left}px`;

        preview.classList.add('active');
    }

    function hidePreview() {
        clearTimeout(showTimer);

        hideTimer = setTimeout(() => {
            preview.classList.add('fade-out');
        }, 500);
        
        hideTimer = setTimeout(() => {
            preview.classList.remove('active');
        }, 1000);
    }

    triggers.forEach(trigger => {

        // Desktop hover
        trigger.addEventListener('mouseenter', () => {
            clearTimeout(showTimer);

            showTimer = setTimeout(() => {
                showPreview(trigger);
            }, 500);
        });

        trigger.addEventListener('mouseleave', hidePreview);

        // Mobile / touch
        trigger.addEventListener('click', (event) => {
            event.preventDefault();

            showPreview(trigger);
        });

    });

    // Keep preview open while hovering over it
    preview.addEventListener('mouseenter', () => {
        clearTimeout(hideTimer);
    });

    preview.addEventListener('mouseleave', hidePreview);

    // Close when clicking outside
    document.addEventListener('click', (event) => {
        if (
            !preview.contains(event.target) &&
            !event.target.closest('.person-preview-trigger')
        ) {
            preview.classList.remove('active');
        }
    });

});