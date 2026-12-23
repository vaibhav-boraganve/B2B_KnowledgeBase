from django.core.management.base import BaseCommand
from django.db import transaction

from api.models import KBEntry

Category = KBEntry.Category

ENTRIES = [
    (
        Category.DATABASE,
        'What is select_related in Django ORM?',
        'select_related performs a SQL JOIN and fetches related ForeignKey and '
        'OneToOne objects in the same query, which avoids the N+1 problem.',
    ),
    (
        Category.DATABASE,
        'When and how to use select_related vs prefetch_related?',
        'Learn how to use select_related for single-valued relations (ForeignKey, '
        'OneToOne). Use prefetch_related for many-valued ones: it runs a second '
        'query and joins the results in Python.',
    ),
    (
        Category.DATABASE,
        'How does transaction.atomic() work?',
        'transaction.atomic() wraps a block in a database transaction. If the block '
        'raises an exception every write inside it is rolled back, otherwise all of '
        'them are committed together.',
    ),
    (
        Category.DATABASE,
        'When should I use Q objects?',
        'Use Q objects when a Django ORM filter needs OR, NOT or nested conditions, '
        'for example Q(question__icontains=term) | Q(answer__icontains=term).',
    ),
    (
        Category.DATABASE,
        'What is a database index and when should I add one?',
        'An index is a data structure that speeds up lookups on a column at the cost '
        'of slower writes and extra storage. Add one to columns you filter, join or '
        'sort on often.',
    ),
    (
        Category.API,
        'What is a JWT token?',
        'A JWT (JSON Web Token) is a signed string of claims. The server verifies the '
        'signature to authenticate a request without storing any session state.',
    ),
    (
        Category.API,
        'What is the difference between a 401 and a 403 response?',
        '401 means the request is not authenticated, for example the JWT is missing or '
        'expired. 403 means the caller is known but lacks permission.',
    ),
    (
        Category.API,
        'How do I make a REST API endpoint idempotent?',
        'Accept a client-generated idempotency key, store it with the first response, '
        'and return the stored response when the same key is sent again.',
    ),
    (
        Category.FRAMEWORK,
        'How do Django signals work?',
        'Signals let one part of an application react to events elsewhere. A '
        'post_save receiver runs after a model is saved and is connected in '
        'AppConfig.ready().',
    ),
    (
        Category.FRAMEWORK,
        'How do custom permissions work in Django REST Framework?',
        'Extend BasePermission and override has_permission(). Returning False gives an '
        'authenticated user a 403 response.',
    ),
    (
        Category.CLOUD,
        'What is the difference between a Docker image and a container?',
        'An image is an immutable template with an application and its dependencies. A '
        'container is a running instance of that image.',
    ),
    (
        Category.CLOUD,
        'What is horizontal scaling in cloud infrastructure?',
        'Horizontal scaling adds more instances behind a load balancer, while vertical '
        'scaling gives a single instance more CPU or memory.',
    ),
    (
        Category.GENERAL,
        'Why should credentials live in environment variables?',
        'Keeping secrets in environment variables or a .env file keeps them out of '
        'version control and lets each environment use its own values.',
    ),
]


class Command(BaseCommand):
    help = 'Seed the knowledge base. Safe to run repeatedly.'

    @transaction.atomic
    def handle(self, *args, **options):
        created_count = 0
        for category, question, answer in ENTRIES:
            _, created = KBEntry.objects.update_or_create(
                question=question,
                defaults={'answer': answer, 'category': category},
            )
            created_count += created
        self.stdout.write(
            self.style.SUCCESS(
                f'{created_count} entries created, '
                f'{len(ENTRIES) - created_count} already present.'
            )
        )
