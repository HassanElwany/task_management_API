# Contributing

Thanks for your interest in Task Management API. This document explains how to set up a development environment, run the tests, and open a pull request.

## Development setup

1. Fork the repository and clone your fork.
2. Create a virtual environment and install the dependencies. Python 3.12 is the version this project is tested with.

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

   On Windows, activate the environment with `.venv\Scripts\activate`.

3. Copy `.env.example` to `.env` and set `DJANGO_SECRET_KEY`.
4. Apply migrations:

   ```bash
   python manage.py migrate
   ```

## Tests

Run the checks before you open a pull request:

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
```

GitHub Actions runs these commands on every pull request. The workflow is `.github/workflows/ci.yml`.

## Pull requests

- Keep the change focused. The API creates, lists, updates, deletes, and completes tasks for the authenticated user.
- Describe the behavior you changed and how you tested it.
- Update `README.md` when an endpoint, setting, or setup step changes.
- Match the style of the surrounding code.
- Do not commit `.env`, database files, or secret keys.

## Reporting issues

Open a GitHub issue with the steps to reproduce, the response you expected, and the response you got. Include the Python and Django versions when the problem depends on them.
