from django.conf import settings
from django.core.cache import caches, InvalidCacheBackendError
from django.core.management.base import BaseCommand, CommandError

CACHE_NAME = getattr(settings, 'CACHE_THIS_ALIAS', 'default')

class Command(BaseCommand):
    """A simple management command which clears the site-wide cache."""
    help = 'Fully clear your site-wide cache.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--cache-name',
            type=str,
            default=CACHE_NAME,
            dest='cache_name',
            help='Name of the cache to clear (default: {})'.format(CACHE_NAME)
        )
        parser.add_argument(
            '--noinput', '--no-input',
            action='store_false',
            dest='interactive',
            help='Tells Django to NOT prompt the user for input of any kind.',
        )

    def handle(self, *args, **options):
        interactive = options['interactive']
        cache_name = options['cache_name']

        try:
            cache = caches[cache_name]
        except InvalidCacheBackendError:
            raise CommandError(f'Cache "{cache_name}" is not configured!')

        if interactive:
            choice = input(f"Clear entire cache {cache_name}? [y/N]: ").lower()
            if choice != 'y':
                return

        cache.clear()
        self.stdout.write(self.style.SUCCESS(f'Entire cache "{cache_name}" has been cleared!\n'))
