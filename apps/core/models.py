from django.conf import settings
from django.core.cache import cache
from django.db import models

from .validators import validate_image_file


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField("criado em", auto_now_add=True)
    updated_at = models.DateTimeField("atualizado em", auto_now=True)

    class Meta:
        abstract = True


class SiteSettings(models.Model):
    """Configurações institucionais editáveis pelo administrador (registro único)."""

    company_name = models.CharField("nome da empresa", max_length=120, default="SEU SONHO IMOBILIÁRIO")
    slogan = models.CharField("slogan", max_length=160, default="Encontre seu lugar. Realize seu sonho.")
    creci = models.CharField("CRECI jurídico", max_length=40, blank=True)
    cnpj = models.CharField("CNPJ", max_length=20, blank=True)
    phone = models.CharField("telefone", max_length=30, blank=True)
    whatsapp = models.CharField("WhatsApp (somente números com DDI)", max_length=20, blank=True,
                                help_text="Ex.: 5511999999999")
    email = models.EmailField("e-mail de contato", blank=True)
    address = models.CharField("endereço", max_length=255, blank=True)
    city = models.CharField("cidade", max_length=80, blank=True)
    state = models.CharField("UF", max_length=2, blank=True)
    business_hours = models.CharField("horário de atendimento", max_length=120, blank=True,
                                      default="Seg. a sex. 8h às 18h • Sáb. 9h às 13h")
    instagram = models.URLField(blank=True)
    facebook = models.URLField(blank=True)
    linkedin = models.URLField(blank=True)
    youtube = models.URLField(blank=True)
    tiktok = models.URLField(blank=True)
    hero_title = models.CharField("título do banner", max_length=160,
                                  default="Encontre seu lugar. Realize seu sonho.")
    hero_subtitle = models.CharField("subtítulo do banner", max_length=255,
                                     default="Casas, apartamentos, terrenos e imóveis comerciais selecionados "
                                             "por corretores que conhecem cada bairro.")
    hero_image = models.ImageField("imagem do banner", upload_to="site/", blank=True,
                                   validators=[validate_image_file])
    about_title = models.CharField("título institucional", max_length=160, default="Mais que imóveis: realizamos sonhos")
    about_text = models.TextField("texto institucional", blank=True)
    years_experience = models.PositiveIntegerField("anos de mercado", default=15)
    google_analytics_id = models.CharField("Google Analytics (G-XXXX)", max_length=40, blank=True)
    google_site_verification = models.CharField("Search Console (código de verificação)", max_length=120, blank=True)
    dpo_name = models.CharField("encarregado de dados (DPO)", max_length=120, blank=True)
    dpo_email = models.EmailField("e-mail do encarregado (DPO)", blank=True)

    class Meta:
        verbose_name = "configuração do site"
        verbose_name_plural = "configurações do site"

    def __str__(self) -> str:
        return self.company_name

    CACHE_KEY = "core:site_settings"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)
        cache.delete(self.CACHE_KEY)

    @classmethod
    def load(cls) -> "SiteSettings":
        timeout = getattr(settings, "SITE_SETTINGS_CACHE_SECONDS", 300)
        if not timeout:
            return cls.objects.get_or_create(pk=1)[0]
        obj = cache.get(cls.CACHE_KEY)
        if obj is None:
            obj, _ = cls.objects.get_or_create(pk=1)
            cache.set(cls.CACHE_KEY, obj, timeout)
        return obj

    @property
    def hero_title_parts(self) -> tuple[str, str]:
        """Divide o título do banner: a última frase aparece destacada em dourado."""
        title = (self.hero_title or "").strip()
        head, sep, tail = title.rstrip(".").rpartition(". ")
        if not sep:
            return title, ""
        return head + ".", tail + ("." if title.endswith(".") else "")

    @property
    def whatsapp_digits(self) -> str:
        return "".join(ch for ch in self.whatsapp if ch.isdigit())


class Testimonial(TimeStampedModel):
    name = models.CharField("nome", max_length=120)
    city = models.CharField("cidade / contexto", max_length=120, blank=True,
                            help_text="Ex.: Comprou um apartamento no Centro")
    text = models.TextField("depoimento")
    rating = models.PositiveSmallIntegerField("nota (1 a 5)", default=5)
    photo = models.ImageField("foto", upload_to="testimonials/", blank=True, validators=[validate_image_file])
    consent_to_publish = models.BooleanField("cliente autorizou a publicação", default=False)
    is_active = models.BooleanField("ativo", default=True)
    order = models.PositiveIntegerField("ordem", default=0)

    class Meta:
        verbose_name = "depoimento"
        verbose_name_plural = "depoimentos"
        ordering = ["order", "-created_at"]

    def __str__(self) -> str:
        return self.name


class ActivityLog(models.Model):
    """Registro de atividades administrativas (auditoria)."""

    class Action(models.TextChoices):
        CREATE = "create", "Criação"
        UPDATE = "update", "Alteração"
        DELETE = "delete", "Exclusão"
        STATUS = "status", "Mudança de status"
        LOGIN = "login", "Login"
        LOGOUT = "logout", "Logout"
        EXPORT = "export", "Exportação"
        PRIVACY = "privacy", "Privacidade / LGPD"
        OTHER = "other", "Outro"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="usuário", null=True, blank=True,
                             on_delete=models.SET_NULL, related_name="activity_logs")
    action = models.CharField("ação", max_length=20, choices=Action.choices)
    model_label = models.CharField("entidade", max_length=80, blank=True)
    object_id = models.CharField("ID", max_length=40, blank=True)
    object_repr = models.CharField("objeto", max_length=255, blank=True)
    description = models.TextField("descrição", blank=True)
    ip_address = models.GenericIPAddressField("IP", null=True, blank=True)
    created_at = models.DateTimeField("data", auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "registro de atividade"
        verbose_name_plural = "registros de atividades"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.get_action_display()} — {self.object_repr}"


class StoredFile(models.Model):
    """Arquivo de mídia guardado no banco (ver apps.core.storage.DatabaseStorage)."""

    name = models.CharField("caminho", max_length=255, unique=True)
    content = models.BinaryField("conteúdo")
    size = models.PositiveIntegerField("tamanho (bytes)", default=0)
    content_type = models.CharField("tipo", max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "arquivo armazenado"
        verbose_name_plural = "arquivos armazenados"

    def __str__(self) -> str:
        return self.name
