from django.core.management.base import BaseCommand, CommandError

from api.models import Company


class Command(BaseCommand):
    help = "Set a company's role, e.g. `manage.py set_role acmecorp admin`."

    def add_arguments(self, parser):
        parser.add_argument('username')
        parser.add_argument('role', choices=Company.Role.values)

    def handle(self, *args, **options):
        updated = Company.objects.filter(
            user__username=options['username']
        ).update(role=options['role'])
        if not updated:
            raise CommandError(f"No company found for user '{options['username']}'.")
        self.stdout.write(
            self.style.SUCCESS(f"{options['username']} is now {options['role']}.")
        )
