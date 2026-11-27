from django.apps import AppConfig


class VideosConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.videos"
    verbose_name = "Vídeos automáticos"

    def ready(self) -> None:
        from . import signals  # noqa: F401
