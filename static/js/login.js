function initLoginForm() {
    console.log(`Initializing login modal feature...`);
    if (USER_IS_AUTHENTICATED) {
        console.log(`Return directly, user is already authenticated, modal should not open.`);
        return;  // stops here, modal never opens, Logged user shouldn't reach here
    }
    // ========================== Login feature without page change, in progress ====================================
    // ------ Listen for clicks on any element with class 'login-button'  -------
    // Step 1: the login button is clicked,  open the modal and  show empty form.
    // Step 2: when user click confirm button in the modal, grab the form's data and 
    // send it with Fetch to the server, then check the response to update the button state and show a message.
    // Step 3: if user click cancel button, just close the modal and clear forms.

    // Small bug to fix:
    // - success message after window reload is not shown, because the page reloads before the message is displayed.
    // if wrong credentials, show error message in the modal, and keep the modal open for user to try again.
    // if clicking from the watchlist or review modal form guest panel (when not logged in)
    //  i can redirect and open this modal, but how to close properly the previous modal? (watchlist or review) and open this one?

    // Get CSRF token for AJAX calls
    function getCSRFToken() {
        return $('[name=csrfmiddlewaretoken]').val();
    }
    
    function showMessage(message, type="success") {
        const messageContainer = $('#message-container');
        messageContainer.html(
            `<div class="alert alert-${type} alert-dismissible fade show">
            <p style="min-width: fit-content;">${message}</p>
            <button type="button" class="btn-close" data-bs-dismiss="alert" aria-label="Close"></button>
            </div>
            `
        );
        messageContainer.fadeIn();
        
        // Hide message after 3,5 seconds
        setTimeout(() => messageContainer.fadeOut(), 4000);
    }

    function resetLoginModal() {
        const loginForm = document.getElementById('loginModalForm');
        const errorContainer = document.getElementById('loginError');
        const modalDialog = document.querySelector('#loginModal .modal-dialog');


        // Reset form fields
        if (loginForm) {
            loginForm.reset();
        }

        // Clear login error
        if (errorContainer) {
            errorContainer.classList.remove('show');
            // errorContainer.querySelector('p').textContent = '';
        }

        // Remove shake animation
        if (modalDialog) {
            modalDialog.classList.remove('login-shake');
        }
    }


    function showLoginError(message) {
        const errorContainer = document.getElementById('loginError');
        
        if (!errorContainer) {
            console.error('Login error container not found!');
            return;
        }
        
        errorContainer.classList.add('show');
        errorContainer.textContent = message;
    }


    function shakeLoginModal() {
        const modalElement = document.getElementById('loginModal');
        const modalDialog = modalElement.querySelector('.modal-dialog');

        // Force browser to restart the animation
        modalDialog.classList.remove('login-shake');
        void modalDialog.offsetWidth;

        modalDialog.classList.add('login-shake');
    }



    const loginModal = new bootstrap.Modal(document.getElementById('loginModal'));
    const loginModalElement = document.getElementById('loginModal');

    // Remove previous error when reopening the modal
    const errorContainer = document.getElementById('loginError');
    errorContainer.classList.remove('show');

    const confirmButton = document.getElementById('confirmLoginModalBtn');
    const cancelBtn = document.getElementById('cancelLoginModalBtn');
    
    // User click on the login button / open the modal,
    $(document).on('click', '.login-button', function(e) {
        // Find and close any currently open modal
        const activeModal = document.querySelector('.modal.show');
        // Wait until the current modal has completely closed
        if (activeModal && activeModal !== loginModal) {
            const activeModalInstance = bootstrap.Modal.getInstance(activeModal);

            // Wait until the current modal has completely closed
            activeModal.addEventListener('hidden.bs.modal', function handler() {
                activeModal.removeEventListener('hidden.bs.modal', handler);
            });

            activeModalInstance.hide();
        }

        resetLoginModal();
        console.log('login button clicked!');
        e.preventDefault(); // preventDefault allow to not recharge the page

        document.getElementById('loginModalFormPanel').style.display  = 'block';
        loginModal.show();
    });

    // Step 2: tracks confirm button and grab the form.
    // Track clicks on all conffirm buttons
    confirmButton.addEventListener('click', function (e) {
        e.preventDefault(); // preventDefault allow to not recharge the page

        //  Initialize variables for method, body, and headers to be used in the fetch request
        let method, body, headers; 

        const loginForm = document.getElementById('loginModalForm');    
        const formData = new FormData(loginForm);

        // Prevent multiple submissions
        confirmButton.disabled = true;
        confirmButton.textContent = 'Connecting...';

        // Construct the URL dynamically
        const url = `/user/login`;
        console.log("AJAX request URL:", url); // Debugging
        method = 'POST';
        body = formData; // for POST, we can send the FormData directly
        headers = {
            'X-CSRFToken': getCSRFToken(), // include CSRF token
            'X-Requested-With': 'XMLHttpRequest'
        };

        // Step 3 send the form with fetch api, as POST and check the result.
        fetch(url, { method: method, body: body, headers: headers,})
        
        .then(response => {
            return response.json();  // Parse response JSON
        })

        .then(data => {
            console.log(data);

            if (data.success) {
                console.log('Successfully logged in.');
                setTimeout(() => {
                    loginModal.hide();
                }, 250);

                const redirectHome = loginModalElement.dataset.redirectHome === 'true';
                //  Check if the request was made from specific page (login/register) 
                // if True redirect to Home'/' else current
                setTimeout(() => {
                    // Reload the current page after a short delay to allow the modal to close smoothly
                    if (redirectHome) {
                        window.location.href = '/';
                    } else {
                        window.location.reload();
                    }
                }, 750);

            } else {
                // Invalid credentials, show error in the modal. 
                console.log('Invalid credentials.');
                showLoginError(data.message);
                shakeLoginModal();
                confirmButton.disabled = false;
                confirmButton.textContent = 'Connect';
                // add active class for shaking effect

                loginForm.addEventListener('input', function() {
                    // Once user type, make the alert fade out
                    const errorContainer = document.getElementById('loginError');
                    
                    errorContainer.classList.remove('show');
                    errorContainer.textContent = '';
                    
                });
            }
        })
        
        .catch(error => {
            console.error('Error', error);
            alert('Failed to logged in, please try again.')
        })

        // .finally(() => {
        // });

    });

    // When user click the Cancel button, close the modal
    cancelBtn.addEventListener('click', function(e) {
        e.preventDefault();
        // select the current modal element and closes it.
        resetLoginModal();
        // errorContainer.classList.remove('show');
        // document.getElementById('loginModalForm').reset();
        bootstrap.Modal.getInstance(document.getElementById('loginModal')).hide();
    });

    // Clear the form and pending data when the modal is closed (either by cancel or close X button)
    document.getElementById('loginModal').addEventListener('hidden.bs.modal', function() {
        // document.getElementById('loginModalForm').reset();
        resetLoginModal();
    });

}

document.addEventListener('DOMContentLoaded', initLoginForm);   