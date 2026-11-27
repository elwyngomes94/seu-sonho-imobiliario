import builtins

from django.db import models

from apps.core.images import unique_upload_path


def video_path(instance, filename):
    return unique_upload_path(f"videos/{instance.property.code}", filename)


class PropertyVideo(models.Model):
    """Vídeo curto (formato vertical, para Reels/Status/Shorts) gerado a partir das fotos do imóvel."""

    class Status(models.TextChoices):
        PENDING = "pending", "Gerando"
        READY = "ready", "Pronto"
        FAILED = "failed", "Falhou"

    property = models.OneToOneField("properties.Property", on_delete=models.CASCADE, related_name="auto_video",
                                    verbose_name="imóvel")
    file = models.FileField("vídeo", upload_to=video_path, blank=True)
    poster = models.ImageField("capa do vídeo", upload_to=video_path, blank=True)
    status = models.CharField("status", max_length=10, choices=Status.choices, default=Status.PENDING)
    error = models.TextField("erro", blank=True)
    headline = models.CharField("chamada", max_length=120, blank=True)
    highlights = models.JSONField("destaques", default=list, blank=True)
    photos_used = models.PositiveSmallIntegerField("fotos usadas", default=0)
    duration = models.FloatField("duração (s)", default=0)
    ai_captions = models.BooleanField("textos criados por IA", default=False)
    signature = models.CharField("assinatura das fotos/dados", max_length=64, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "vídeo automático"
        verbose_name_plural = "vídeos automáticos"

    def __str__(self) -> str:
        return f"Vídeo {self.property.code} ({self.get_status_display()})"

    @builtins.property
    def is_ready(self) -> bool:
        return self.status == self.Status.READY and bool(self.file)
