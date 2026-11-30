from datetime import timedelta

from django.contrib.admin.sites import site
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APITestCase

from .models import CustomUser


def future_due_date(days=3):
    """Return a UTC timestamp string the API will accept."""
    due = (timezone.now() + timedelta(days=days)).replace(microsecond=0)
    return due.isoformat().replace('+00:00', 'Z')


class AdminRegistrationTests(TestCase):
    def test_custom_user_uses_the_django_user_admin(self):
        self.assertIsInstance(site._registry[CustomUser], UserAdmin)

    def test_admin_login_page_is_available(self):
        response = self.client.get('/admin/login/')
        self.assertEqual(response.status_code, 200)


class TokenTests(APITestCase):
    def setUp(self):
        self.password = 'pass-word-123'
        get_user_model().objects.create_user(
            username='hassan',
            email='hassan@example.com',
            password=self.password,
        )

    def test_obtain_refresh_and_blacklist(self):
        obtain = self.client.post(
            '/api/token/',
            {'username': 'hassan', 'password': self.password},
            format='json',
        )
        self.assertEqual(obtain.status_code, 200)
        self.assertIn('access', obtain.data)
        self.assertIn('refresh', obtain.data)

        refresh = self.client.post(
            '/api/token/refresh/',
            {'refresh': obtain.data['refresh']},
            format='json',
        )
        self.assertEqual(refresh.status_code, 200)
        self.assertIn('access', refresh.data)

        blacklist = self.client.post(
            '/api/token/blacklist/',
            {'refresh': obtain.data['refresh']},
            format='json',
        )
        self.assertEqual(blacklist.status_code, 200)
        self.assertEqual(blacklist.data, {})

        rejected = self.client.post(
            '/api/token/refresh/',
            {'refresh': obtain.data['refresh']},
            format='json',
        )
        self.assertEqual(rejected.status_code, 401)

    def test_invalid_credentials_are_rejected(self):
        response = self.client.post(
            '/api/token/',
            {'username': 'hassan', 'password': 'wrong-password'},
            format='json',
        )
        self.assertEqual(response.status_code, 401)


class TaskApiTests(APITestCase):
    list_url = '/api/tasks/'

    def setUp(self):
        self.password = 'pass-word-123'
        user_model = get_user_model()
        self.user = user_model.objects.create_user(
            username='hassan',
            email='hassan@example.com',
            password=self.password,
        )
        self.other = user_model.objects.create_user(
            username='sara',
            email='sara@example.com',
            password=self.password,
        )

    def payload(self, **overrides):
        data = {
            'title': 'Prepare the proposal',
            'description': 'Draft the scope and timeline.',
            'due_date': future_due_date(),
            'priority': 'High',
        }
        data.update(overrides)
        return data

    def authenticate(self, username='hassan'):
        response = self.client.post(
            '/api/token/',
            {'username': username, 'password': self.password},
            format='json',
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.client.credentials(HTTP_AUTHORIZATION='Bearer ' + response.data['access'])
        return response

    def create_task(self, **overrides):
        response = self.client.post(self.list_url, self.payload(**overrides), format='json')
        self.assertEqual(response.status_code, 201, response.content)
        return response

    def test_task_endpoints_require_authentication(self):
        requests = [
            ('get', self.list_url),
            ('post', self.list_url),
            ('get', '/api/tasks/1/'),
            ('patch', '/api/tasks/1/'),
            ('put', '/api/tasks/1/'),
            ('delete', '/api/tasks/1/'),
            ('patch', '/api/tasks/1/complete/'),
            ('put', '/api/tasks/1/complete/'),
        ]
        for method, path in requests:
            response = getattr(self.client, method)(path, format='json')
            self.assertEqual(response.status_code, 401, path)
            self.assertEqual(
                response.data['detail'],
                'Authentication credentials were not provided.',
            )

    def test_invalid_bearer_token_is_rejected(self):
        self.client.credentials(HTTP_AUTHORIZATION='Bearer not-a-token')
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, 401)

    def test_session_login_can_list_tasks(self):
        logged_in = self.client.login(username='hassan', password=self.password)
        self.assertTrue(logged_in)
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, [])

        browsable = self.client.get(self.list_url, HTTP_ACCEPT='text/html')
        self.assertEqual(browsable.status_code, 200)
        self.assertIn('text/html', browsable['Content-Type'])

    def test_create_list_and_retrieve(self):
        self.authenticate()
        created = self.create_task()
        self.assertEqual(
            set(created.data),
            {
                'id',
                'title',
                'description',
                'due_date',
                'priority',
                'status',
                'owner',
                'completed_at',
            },
        )
        self.assertEqual(created.data['title'], 'Prepare the proposal')
        self.assertEqual(created.data['status'], 'Pending')
        self.assertIsNone(created.data['completed_at'])
        self.assertEqual(created.data['owner'], self.user.id)
        self.assertTrue(created.data['due_date'].endswith('Z'))

        listed = self.client.get(self.list_url)
        self.assertEqual(listed.status_code, 200)
        self.assertEqual([task['id'] for task in listed.data], [created.data['id']])

        detail_url = f"/api/tasks/{created.data['id']}/"
        retrieved = self.client.get(detail_url)
        self.assertEqual(retrieved.status_code, 200)
        self.assertEqual(retrieved.data, created.data)

    def test_list_contains_only_the_callers_tasks_and_is_ordered_by_due_date(self):
        self.authenticate()
        self.create_task(title='Later', due_date=future_due_date(5))
        self.create_task(title='Sooner', due_date=future_due_date(1))

        own_list = self.client.get(self.list_url)
        self.assertEqual(
            [task['title'] for task in own_list.data],
            ['Sooner', 'Later'],
        )

        self.authenticate('sara')
        other_list = self.client.get(self.list_url)
        self.assertEqual(other_list.status_code, 200)
        self.assertEqual(other_list.data, [])

        hidden = self.client.get(f"/api/tasks/{own_list.data[0]['id']}/")
        self.assertEqual(hidden.status_code, 404)
        self.assertEqual(hidden.data['detail'], 'No Task matches the given query.')

    def test_owner_is_assigned_by_the_server(self):
        self.authenticate()
        created = self.create_task(owner=self.other.id)
        self.assertEqual(created.data['owner'], self.user.id)

        detail_url = f"/api/tasks/{created.data['id']}/"
        updated = self.client.patch(
            detail_url,
            {'owner': self.other.id, 'title': 'Still mine'},
            format='json',
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.data['owner'], self.user.id)
        self.assertEqual(updated.data['title'], 'Still mine')

    def test_patch_and_put_update_a_task(self):
        self.authenticate()
        created = self.create_task()
        detail_url = f"/api/tasks/{created.data['id']}/"

        patched = self.client.patch(
            detail_url,
            {'priority': 'Low'},
            format='json',
        )
        self.assertEqual(patched.status_code, 200)
        self.assertEqual(patched.data['priority'], 'Low')
        self.assertEqual(patched.data['title'], 'Prepare the proposal')

        replaced = self.client.put(
            detail_url,
            {
                'title': 'Send the proposal',
                'due_date': future_due_date(4),
                'priority': 'Medium',
            },
            format='json',
        )
        self.assertEqual(replaced.status_code, 200)
        self.assertEqual(replaced.data['title'], 'Send the proposal')
        self.assertEqual(replaced.data['priority'], 'Medium')
        self.assertEqual(replaced.data['description'], 'Draft the scope and timeline.')

        missing = self.client.put(detail_url, {'title': 'Only a title'}, format='json')
        self.assertEqual(missing.status_code, 400)
        self.assertEqual(missing.data['due_date'][0], 'This field is required.')
        self.assertEqual(missing.data['priority'][0], 'This field is required.')

    def test_delete_removes_the_task(self):
        self.authenticate()
        created = self.create_task()
        detail_url = f"/api/tasks/{created.data['id']}/"

        deleted = self.client.delete(detail_url)
        self.assertEqual(deleted.status_code, 204)
        self.assertEqual(deleted.content, b'')

        missing = self.client.get(detail_url)
        self.assertEqual(missing.status_code, 404)

    def test_mark_complete_sets_status_and_timestamp(self):
        self.authenticate()
        created = self.create_task()
        complete_url = f"/api/tasks/{created.data['id']}/complete/"

        not_allowed = self.client.get(complete_url)
        self.assertEqual(not_allowed.status_code, 405)

        completed = self.client.patch(
            complete_url,
            {'title': 'This body is ignored'},
            format='json',
        )
        self.assertEqual(completed.status_code, 200)
        self.assertEqual(completed.data['title'], 'Prepare the proposal')
        self.assertEqual(completed.data['status'], 'Completed')
        self.assertIsNotNone(completed.data['completed_at'])
        self.assertTrue(completed.data['completed_at'].endswith('Z'))

        again = self.client.put(complete_url, {}, format='json')
        self.assertEqual(again.status_code, 404)

    def test_mark_complete_is_limited_to_the_owners_pending_tasks(self):
        self.authenticate()
        created = self.create_task()
        task_id = created.data['id']

        self.authenticate('sara')
        foreign = self.client.patch(f'/api/tasks/{task_id}/complete/', {}, format='json')
        self.assertEqual(foreign.status_code, 404)

    def test_pending_task_can_be_completed_after_the_due_date(self):
        self.authenticate()
        created = self.create_task()
        from .models import Task

        task = Task.objects.get(pk=created.data['id'])
        task.due_date = timezone.now() - timedelta(days=1)
        task.save(update_fields=['due_date'])

        completed = self.client.patch(
            f"/api/tasks/{task.id}/complete/",
            format='json',
        )
        self.assertEqual(completed.status_code, 200)
        self.assertEqual(completed.data['status'], 'Completed')

    def test_status_change_keeps_completed_at_in_sync(self):
        self.authenticate()
        created = self.create_task(status='Completed')
        self.assertEqual(created.data['status'], 'Completed')
        self.assertIsNotNone(created.data['completed_at'])

        detail_url = f"/api/tasks/{created.data['id']}/"
        reopened = self.client.patch(detail_url, {'status': 'Pending'}, format='json')
        self.assertEqual(reopened.status_code, 200)
        self.assertEqual(reopened.data['status'], 'Pending')
        self.assertIsNone(reopened.data['completed_at'])

        closed = self.client.patch(detail_url, {'status': 'Completed'}, format='json')
        self.assertEqual(closed.status_code, 200)
        self.assertEqual(closed.data['status'], 'Completed')
        self.assertIsNotNone(closed.data['completed_at'])

    def test_input_validation(self):
        self.authenticate()

        missing = self.client.post(self.list_url, {}, format='json')
        self.assertEqual(missing.status_code, 400)
        self.assertEqual(missing.data['title'][0], 'This field is required.')
        self.assertEqual(missing.data['due_date'][0], 'This field is required.')
        self.assertEqual(missing.data['priority'][0], 'This field is required.')

        blank = self.create_is_bad(self.payload(title='   '))
        self.assertEqual(blank.data['title'][0], 'This field may not be blank.')

        trimmed = self.create_task(title='  Ship it  ', description='  notes  ')
        self.assertEqual(trimmed.data['title'], 'Ship it')
        self.assertEqual(trimmed.data['description'], 'notes')

        blank_description = self.create_task(description='   ')
        self.assertEqual(blank_description.data['description'], '')

        past = self.create_is_bad(self.payload(due_date=future_due_date(-1)))
        self.assertEqual(past.data['due_date'][0], 'The due date must be in the future.')

        invalid_priority = self.create_is_bad(self.payload(priority='Urgent'))
        self.assertEqual(
            invalid_priority.data['priority'][0],
            '"Urgent" is not a valid choice.',
        )

        too_long = self.create_is_bad(self.payload(title='A' * 256))
        self.assertEqual(too_long.status_code, 400)
        self.assertIn('title', too_long.data)

        optional = self.payload()
        del optional['description']
        created = self.client.post(self.list_url, optional, format='json')
        self.assertEqual(created.status_code, 201, created.content)
        self.assertIsNone(created.data['description'])

    def create_is_bad(self, payload):
        response = self.client.post(self.list_url, payload, format='json')
        self.assertEqual(response.status_code, 400, response.content)
        return response
