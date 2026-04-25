import pytest

import config.settings as settings


class TestSettings:
    def test_secret_key_is_set(self):
        assert isinstance(settings.SECRET_KEY, str)
        assert len(settings.SECRET_KEY) > 0

    def test_debug_is_bool(self):
        assert isinstance(settings.DEBUG, bool)

    def test_allowed_hosts_is_list(self):
        assert isinstance(settings.ALLOWED_HOSTS, list)
        assert len(settings.ALLOWED_HOSTS) > 0
        assert "*" not in settings.ALLOWED_HOSTS

    def test_default_allowed_hosts_are_local_only(self):
        assert settings._default_allowed_hosts() == [
            "localhost",
            "127.0.0.1",
            "testserver",
            "django",
        ]

    def test_get_secret_key_uses_debug_fallback(self, monkeypatch):
        monkeypatch.delenv("DJANGO_SECRET_KEY", raising=False)
        assert settings._get_secret_key(debug=True) == "dev-only-insecure-key"

    def test_get_secret_key_requires_env_when_debug_disabled(self, monkeypatch):
        monkeypatch.delenv("DJANGO_SECRET_KEY", raising=False)
        with pytest.raises(RuntimeError, match="DJANGO_SECRET_KEY"):
            settings._get_secret_key(debug=False)

    def test_get_allowed_hosts_parses_csv(self, monkeypatch):
        monkeypatch.setenv("DJANGO_ALLOWED_HOSTS", "example.com, grafana.example.com")
        assert settings._get_allowed_hosts(debug=False) == [
            "example.com",
            "grafana.example.com",
        ]

    def test_get_allowed_hosts_requires_env_when_debug_disabled(self, monkeypatch):
        monkeypatch.delenv("DJANGO_ALLOWED_HOSTS", raising=False)
        with pytest.raises(RuntimeError, match="DJANGO_ALLOWED_HOSTS"):
            settings._get_allowed_hosts(debug=False)

    def test_no_real_database_configured(self):
        # Settings declares DATABASES = {} — no persistent storage.
        # Django 6+ injects a dummy backend; verify no real engine is present.
        for db in settings.DATABASES.values():
            assert db.get("ENGINE") == "django.db.backends.dummy"

    def test_installed_apps_includes_django_prometheus(self):
        assert "django_prometheus" in settings.INSTALLED_APPS

    def test_installed_apps_includes_demo(self):
        assert "demo" in settings.INSTALLED_APPS

    def test_middleware_starts_with_prometheus_before(self):
        assert settings.MIDDLEWARE[0] == "django_prometheus.middleware.PrometheusBeforeMiddleware"

    def test_middleware_ends_with_prometheus_after(self):
        assert settings.MIDDLEWARE[-1] == "django_prometheus.middleware.PrometheusAfterMiddleware"

    def test_root_urlconf(self):
        assert settings.ROOT_URLCONF == "config.urls"

    def test_wsgi_application(self):
        assert settings.WSGI_APPLICATION == "config.wsgi.application"
