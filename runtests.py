import os
import sys
import django
from django.conf import settings
from django.test.utils import get_runner

def run_tests():
    os.environ['DJANGO_SETTINGS_MODULE'] = 'tests.settings'
    if not settings.configured:
        settings.configure(
            DEBUG=True,
            DATABASES={
                'default': {
                    'ENGINE': 'django.db.backends.sqlite3',
                    'NAME': ':memory:',
                }
            },
            CACHES={
                'default': {
                    'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
                }
            },
            INSTALLED_APPS=[
                'cache_this',
            ],
            SECRET_KEY='test-key-not-for-production',
            USE_TZ=True,
        )
    django.setup()
    TestRunner = get_runner(settings)
    test_runner = TestRunner(verbosity=1, interactive=False)
    failures = test_runner.run_tests(['tests'])
    sys.exit(bool(failures))

if __name__ == '__main__':
    run_tests()
