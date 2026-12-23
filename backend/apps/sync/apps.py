import os
import sys
import threading
import time

from django.apps import AppConfig


_sync_thread_started = False
_sync_lock = threading.Lock()


def _run_sync_loop():
    from django.conf import settings
    from django.core.management import call_command

    interval = getattr(settings, "SYNC_INTERVAL_SECONDS", 300)
    while True:
        if getattr(settings, "SYNC_CLOUD_URL", "") and getattr(settings, "SYNC_CLOUD_TOKEN", ""):
            if not _sync_lock.locked():
                try:
                    with _sync_lock:
                        call_command("run_sync", verbosity=0)
                except Exception:
                    pass
        time.sleep(max(30, interval))


class SyncConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.sync"

    def ready(self):
        global _sync_thread_started
        from . import signals  # noqa: F401

        if _sync_thread_started:
            return

        # Avoid starting duplicate threads under Django's development reloader.
        if os.environ.get("RUN_MAIN") != "true" and os.environ.get("WERKZEUG_RUN_MAIN") != "true":
            if os.environ.get("DJANGO_AUTORELOAD", "").lower() in {"1", "true"}:
                return

        # In runserver, start only in the reloaded child process.
        if "runserver" in sys.argv:
            if os.environ.get("RUN_MAIN") != "true":
                return

        if len(sys.argv) > 1 and sys.argv[1] in {"migrate", "makemigrations", "check", "test", "shell", "showmigrations"}:
            return

        _sync_thread_started = True
        thread = threading.Thread(target=_run_sync_loop, name="billing-cloud-sync", daemon=True)
        thread.start()
