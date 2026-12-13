from django.test import TestCase

# import datetime

from user.models import User
from django.urls import reverse

class LoginLogoutTest(TestCase):

    # def setUpTestData(self):
    #     self.user = User.objects.create_user(username="testuser", password="TestPassword123!")

    def setUp(self):
        # Create a user available to all tests
        self.username = "testuser"
        self.password = "TestPassword123!"

        self.user = User.objects.create_user(
            username=self.username,
            password=self.password
        )

        self.login_url = reverse('user:login')
        self.home_url = reverse('main:home')

    # --------------------------------------------------
    # GET REQUESTS
    # --------------------------------------------------

    def test_login_page_loads(self):
        """Unauthenticated user can access the login page."""

        response = self.client.get(self.login_url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'user/login.html')

    def test_authenticated_user_redirected_from_login_page(self):
        """Already authenticated users should be redirected home."""

        self.client.force_login(self.user)

        response = self.client.get(self.login_url)

        self.assertRedirects(
            response,
            self.home_url,
            fetch_redirect_response=False
        )

    # --------------------------------------------------
    # STANDALONE LOGIN FORM
    # --------------------------------------------------

    def test_standalone_login_with_correct_credentials(self):
        """Correct credentials should authenticate and redirect."""

        response = self.client.post(self.login_url, {
            'username': self.username,
            'password': self.password,
        })

        self.assertRedirects(
            response,
            self.home_url,
            fetch_redirect_response=False
        )

        # Verify that the user is authenticated in the session
        self.assertEqual(
            int(self.client.session['_auth_user_id']),
            self.user.pk
        )

    def test_standalone_login_with_incorrect_credentials(self):
        """Incorrect credentials should return the login page."""

        response = self.client.post(self.login_url, {
            'username': self.username,
            'password': 'WrongPassword123!',
        })

        self.assertEqual(response.status_code, 401)
        self.assertTemplateUsed(response, 'user/login.html')

        # User must remain unauthenticated
        self.assertNotIn('_auth_user_id', self.client.session)

    # --------------------------------------------------
    # MODAL LOGIN (AJAX / FETCH)
    # --------------------------------------------------

    def test_modal_login_with_correct_credentials(self):
        """Correct AJAX credentials should return JSON success."""

        response = self.client.post(
            self.login_url,
            {
                'username': self.username,
                'password': self.password,
            },
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertTrue(data['success'])
        self.assertIn('message', data)

        # Verify that the session is authenticated
        self.assertEqual(
            int(self.client.session['_auth_user_id']),
            self.user.pk
        )

    def test_modal_login_with_incorrect_credentials(self):
        """Incorrect AJAX credentials should return JSON error."""

        response = self.client.post(
            self.login_url,
            {
                'username': self.username,
                'password': 'WrongPassword123!',
            },
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )

        self.assertEqual(response.status_code, 401)

        data = response.json()

        self.assertFalse(data['success'])
        self.assertEqual(
            data['message'],
            'Invalid username or password.'
        )

        # User must remain unauthenticated
        self.assertNotIn('_auth_user_id', self.client.session)




    # def test_login_page(self):
    #     """Test that the login page loads correctly."""
    #     # response = self.client.get("/user/login")
    #     response = self.client.get(reverse("user:login"))
    #     self.assertNotEqual(response.status_code, 404)
    #     self.assertEqual(response.status_code, 200)
    #     self.assertContains(response, "login")
    #     self.assertTemplateUsed(response, "user/login.html")

    # def test_user_login(self):
    #     """Test that a user can log in with correct credentials."""
    #     fail_login = self.client.login(username="user", password="password")
    #     login = self.client.login(username="testuser", password="testpass")
    #     self.assertFalse(fail_login)
    #     self.assertTrue(login)


    # def test_user_logout(self):
    #     self.client.login(username="testuser", password="testpass")
    #     response = self.client.get(reverse("user:logout"))
    #     self.assertNotEqual(response.status_code, 404)  # Redirect after logout
    #     self.assertEqual(response.status_code, 302)  # Redirect after logout
    #     self.assertRedirects(response, "main:home")




class ProfileViewTest(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(username="testuser", password="testpass")

        print(
            "\n\n ** Loading necessary component for testing Profile's view with setUpTestDAta **\n\n",
        )

    def test_profile_view_logged_in(self):
        self.client.login(username="testuser", password="testpass")
        response = self.client.get(f"/user/profile/{self.user.pk}")
        url = reverse("user:profile_page", kwargs={"pk": self.user.pk})

        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "user/profile_page.html")

    def test_profile_view_not_logged_in(self):
        url = reverse("user:profile_page", kwargs={"pk": self.user.pk})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)

        response = self.client.get(f"/user/profile/{self.user.pk}")
        self.assertEqual(response.status_code, 302)  # Redirect to login page
