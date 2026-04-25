import os


def _env_flag(name: str, *, default: bool) -> bool:
    value = os.environ.get(name)
    if value is None:
        return default
    return value.lower() in {"1", "true", "yes", "on"}


def _default_allowed_hosts() -> list[str]:
    return ["localhost", "127.0.0.1", "testserver", "django"]


def _get_secret_key(*, debug: bool) -> str:
    secret_key = os.environ.get("DJANGO_SECRET_KEY")
    if secret_key:
        return secret_key
    if debug:
        return "dev-only-insecure-key"
    raise RuntimeError("DJANGO_SECRET_KEY must be set when DJANGO_DEBUG=false")


def _get_allowed_hosts(*, debug: bool) -> list[str]:
    raw_hosts = os.environ.get("DJANGO_ALLOWED_HOSTS")
    if raw_hosts:
        hosts = [host.strip() for host in raw_hosts.split(",") if host.strip()]
        if hosts:
            return hosts
    if debug:
        return _default_allowed_hosts()
    raise RuntimeError("DJANGO_ALLOWED_HOSTS must be set when DJANGO_DEBUG=false")


DEBUG = _env_flag("DJANGO_DEBUG", default=True)
SECRET_KEY = _get_secret_key(debug=DEBUG)
ALLOWED_HOSTS = _get_allowed_hosts(debug=DEBUG)

INSTALLED_APPS = [
    "django_prometheus",
    "demo",
]

MIDDLEWARE = [
    "django_prometheus.middleware.PrometheusBeforeMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django_prometheus.middleware.PrometheusAfterMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

# No database needed — this demo uses only in-memory mock data.
DATABASES = {}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
