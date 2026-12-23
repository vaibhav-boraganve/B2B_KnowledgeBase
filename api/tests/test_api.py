from unittest.mock import patch

from django.contrib.auth.models import User
from django.urls import reverse
from rest_framework.test import APITestCase

from api.models import Company, KBEntry, QueryLog

PASSWORD = 'securepass123'


class BaseTestCase(APITestCase):
    def make_company(self, username, role=Company.Role.CLIENT):
        user = User.objects.create_user(username, f'{username}@example.com', PASSWORD)
        Company.objects.filter(user=user).update(role=role)
        return Company.objects.get(user=user)

    def login(self, username):
        """Authenticate with a real JWT so the auth stack is exercised."""
        response = self.client.post(
            reverse('login'), {'username': username, 'password': PASSWORD}
        )
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")


class SignalTests(BaseTestCase):
    def test_company_created_once_with_unique_key(self):
        first, second = self.make_company('one'), self.make_company('two')
        self.assertTrue(first.api_key)
        self.assertNotEqual(first.api_key, second.api_key)

        first.user.save()
        self.assertEqual(Company.objects.filter(user=first.user).count(), 1)
        self.assertEqual(Company.objects.get(user=first.user).api_key, first.api_key)


class AuthTests(BaseTestCase):
    payload = {
        'username': 'acmecorp',
        'password': PASSWORD,
        'company_name': 'Acme Corp',
        'email': 'dev@acmecorp.com',
    }

    def test_register_returns_usable_token_and_key(self):
        response = self.client.post(reverse('register'), self.payload)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(
            set(response.data), {'username', 'company_name', 'api_key', 'access'}
        )
        company = Company.objects.get(user__username='acmecorp')
        self.assertEqual(company.company_name, 'Acme Corp')
        self.assertEqual(response.data['api_key'], company.api_key)

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")
        response = self.client.post(reverse('kb-query'), {'search': 'x'})
        self.assertEqual(response.status_code, 200)

    def test_register_ignores_role_and_api_key(self):
        self.client.post(
            reverse('register'), {**self.payload, 'role': 'admin', 'api_key': 'mine'}
        )
        company = Company.objects.get(user__username='acmecorp')
        self.assertEqual(company.role, Company.Role.CLIENT)
        self.assertNotEqual(company.api_key, 'mine')

    def test_register_duplicate_username(self):
        self.client.post(reverse('register'), self.payload)
        response = self.client.post(reverse('register'), self.payload)
        self.assertEqual(response.status_code, 400)
        self.assertIn('username', response.data)

    def test_register_missing_fields(self):
        response = self.client.post(reverse('register'), {})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(set(response.data), set(self.payload))

    def test_login(self):
        company = self.make_company('acmecorp')
        response = self.client.post(
            reverse('login'), {'username': 'acmecorp', 'password': PASSWORD}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(set(response.data), {'access', 'company_name', 'api_key'})
        self.assertEqual(response.data['api_key'], company.api_key)

    def test_login_invalid_credentials(self):
        self.make_company('acmecorp')
        response = self.client.post(
            reverse('login'), {'username': 'acmecorp', 'password': 'wrong'}
        )
        self.assertEqual(response.status_code, 401)
        self.assertIn('detail', response.data)


class KBQueryTests(BaseTestCase):
    def setUp(self):
        self.company = self.make_company('acmecorp')
        self.entry = KBEntry.objects.create(
            question='What is select_related?', answer='A SQL JOIN.', category='database'
        )
        KBEntry.objects.create(
            question='How to avoid N+1?', answer='Use SELECT_RELATED.', category='database'
        )
        KBEntry.objects.create(question='What is a JWT?', answer='A token.', category='api')
        self.url = reverse('kb-query')

    def test_requires_token(self):
        response = self.client.post(self.url, {'search': 'jwt'})
        self.assertEqual(response.status_code, 401)
        self.assertEqual(QueryLog.objects.count(), 0)

    def test_matches_question_and_answer_and_logs(self):
        self.login('acmecorp')
        response = self.client.post(self.url, {'search': 'select_related'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['search'], 'select_related')
        self.assertEqual(response.data['count'], 2)
        self.assertEqual(
            response.data['results'][0],
            {
                'id': str(self.entry.id),
                'question': 'What is select_related?',
                'answer': 'A SQL JOIN.',
                'category': 'database',
            },
        )
        log = QueryLog.objects.get()
        self.assertEqual(
            (log.company, log.search_term, log.results_count),
            (self.company, 'select_related', 2),
        )

    def test_no_match_is_still_logged(self):
        self.login('acmecorp')
        response = self.client.post(self.url, {'search': 'kubernetes'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 0)
        self.assertEqual(response.data['results'], [])
        self.assertEqual(QueryLog.objects.get().results_count, 0)

    def test_missing_blank_or_too_long_search(self):
        self.login('acmecorp')
        for body in ({}, {'search': ''}, {'search': '   '}, {'search': 'x' * 256}):
            with self.subTest(body=body):
                response = self.client.post(self.url, body)
                self.assertEqual(response.status_code, 400)
        self.assertEqual(QueryLog.objects.count(), 0)

    def test_company_in_body_is_ignored(self):
        other = self.make_company('rival')
        self.login('acmecorp')
        self.client.post(self.url, {'search': 'jwt', 'company': other.id})
        self.assertEqual(QueryLog.objects.get().company, self.company)

    def test_no_results_returned_when_logging_fails(self):
        self.login('acmecorp')
        self.client.raise_request_exception = False
        with patch('api.views.QueryLog.objects.create', side_effect=RuntimeError):
            response = self.client.post(self.url, {'search': 'jwt'})
        self.assertEqual(response.status_code, 500)
        self.assertEqual(QueryLog.objects.count(), 0)


class UsageSummaryTests(BaseTestCase):
    url = '/api/admin/usage-summary/'

    def test_requires_token(self):
        self.assertEqual(self.client.get(self.url).status_code, 401)

    def test_client_is_forbidden(self):
        self.make_company('acmecorp')
        self.login('acmecorp')
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_django_superuser_without_admin_role_is_forbidden(self):
        User.objects.create_superuser('root', 'root@example.com', PASSWORD)
        self.login('root')
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_admin_with_no_queries(self):
        self.make_company('boss', Company.Role.ADMIN)
        self.login('boss')
        response = self.client.get(self.url)
        self.assertEqual(
            response.data,
            {'total_queries': 0, 'active_companies': 0, 'top_search_terms': []},
        )

    def test_admin_sees_aggregates(self):
        self.make_company('boss', Company.Role.ADMIN)
        one, two = self.make_company('one'), self.make_company('two')
        # term1 is searched once, term2 twice ... term6 six times.
        for n in range(1, 7):
            for i in range(n):
                QueryLog.objects.create(
                    company=one if i % 2 else two,
                    search_term=f'term{n}',
                    results_count=0,
                )
        self.login('boss')
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['total_queries'], 21)
        self.assertEqual(response.data['active_companies'], 2)
        self.assertEqual(
            list(response.data['top_search_terms']),
            [{'search_term': f'term{n}', 'count': n} for n in (6, 5, 4, 3, 2)],
        )
