// Trigger with the checkbox between 1 input Exact year or two inputs range years.
document.getElementById('toggleDateRange').addEventListener('change', function() {
    const exactDateField = document.getElementById('exactDateField');
    const rangeDateField = document.getElementById('rangeDateField');
    const exactYearActif = document.getElementById('exact-year-actif');
    const RangeYearActif = document.getElementById('range-year-actif');
    
    if (this.checked) {
        exactDateField.style.display = 'none';
        rangeDateField.style.display = 'inline-block';
        exactYearActif.style.display = 'none';
        RangeYearActif.style.display = 'inline-block';
      // Clear the exact date field to avoid conflicting filters
        document.querySelector('#exactDateField input').value = '';
        
    } else {
        exactDateField.style.display = 'inline-block';
        rangeDateField.style.display = 'none';
        exactYearActif.style.display = 'inline-block';
        RangeYearActif.style.display = 'none';
        // Clear the range fields
        document.querySelectorAll('#rangeDateField input').forEach(input => input.value = '');
    }
});


// ========   Clean the url of empty parameters, only keep valid ones   ==============
document.addEventListener('htmx:configRequest', (event) => {
    // Only touch the filter form, not sort-by or the paginator
    if (!event.target.matches('#filter-form')) return;
    // Get the parameters from the event detail
    console.log("htmx:configRequest event detected for filter-form");
    const params = event.detail.parameters;

    for (const key of Object.keys(params)) {
        const value = params[key];
        // Remove empty fields, and content_type=all (the view already defaults to 'all')
        if (value === '' || (key === 'content_type' && value === 'all')) {
            delete params[key];
        }
    }
});