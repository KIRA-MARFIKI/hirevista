#hirevista_project/usr/bin/env python
"""Django's command-line utility for administrative tasks."""
import os
import sys
import site

# Add the virtual environment's site-packages to the Python path
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJECT_ROOT = os.path.dirname(BASE_DIR)

# Add virtual environment paths
site.addsitedir(os.path.join(PROJECT_ROOT, 'env', 'Lib', 'site-packages'))

# Add project paths
sys.path.append(BASE_DIR)
sys.path.append(PROJECT_ROOT)


def main():
    """Run administrative tasks."""
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'hirevista_project.settings')
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            "available on your PYTHONPATH environment variable? Did you "
            "forget to activate a virtual environment?"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == '__main__':
    main()
