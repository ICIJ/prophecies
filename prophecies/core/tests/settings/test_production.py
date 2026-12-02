import os
import subprocess
import sys

from django.conf import settings
from django.test import SimpleTestCase

PRINT_SECRET_KEY = (
    "import environ; environ.Env.read_env = classmethod(lambda cls, *args, **kwargs: None); "
    "from django.conf import settings; print(settings.SECRET_KEY)"
)


def load_production_settings(**env):
    environ = {key: value for key, value in os.environ.items() if key != "SECRET_KEY"}
    environ.update(env, DJANGO_SETTINGS_MODULE="prophecies.settings.production")
    command = [sys.executable, "-c", PRINT_SECRET_KEY]
    return subprocess.run(command, env=environ, cwd=settings.BASE_DIR, capture_output=True, text=True, check=False)


class TestProductionSettings(SimpleTestCase):
    def test_it_refuses_to_start_without_a_secret_key(self):
        result = load_production_settings()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("SECRET_KEY", result.stderr)

    def test_it_reads_the_secret_key_from_the_environment(self):
        result = load_production_settings(SECRET_KEY="from-the-environment")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "from-the-environment")
