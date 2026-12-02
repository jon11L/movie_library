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
