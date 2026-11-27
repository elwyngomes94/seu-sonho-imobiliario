from django.conf import settings
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError("O e-mail é obrigatório.")
        email = self.normalize_email(email).lower()
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("role", User.Role.ADMIN)
        if extra_fields.get("is_staff") is not True or extra_fields.get("is_superuser") is not True:
            raise ValueError("Superusuário precisa de is_staff=True e is_superuser=True.")
        return self._create_user(email, password, **extra_fields)


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "admin", "Administrador"
        BROKER = "broker", "Corretor"
        CLIENT = "client", "Cliente"

    username = None
    email = models.EmailField("e-mail", unique=True)
    role = models.CharField("perfil", max_length=10, choices=Role.choices, default=Role.CLIENT, db_index=True)
    phone = models.CharField("telefone", max_length=20, blank=True)
    whatsapp = models.CharField("WhatsApp", max_length=20, blank=True)
    privacy_accepted_at = models.DateTimeField("aceite da política de privacidade", null=True, blank=True)
    marketing_opt_in = models.BooleanField("aceita receber novidades", default=False)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["first_name"]

    objects = UserManager()

    class Meta:
        verbose_name = "usuário"
        verbose_name_plural = "usuários"
        ordering = ["first_name", "last_name"]

    def __str__(self) -> str:
        return self.get_full_name() or self.email

    @property
    def is_admin_role(self) -> bool:
        return self.is_superuser or self.role == self.Role.ADMIN

    @property
    def is_broker_role(self) -> bool:
        return self.role == self.Role.BROKER

    @property
    def is_client_role(self) -> bool:
        return self.role == self.Role.CLIENT


class DataDeletionRequest(models.Model):
    """Solicitação do titular para exclusão/anonimização de dados (LGPD, art. 18)."""

    class Status(models.TextChoices):
        PENDING = "pending", "Recebida"
        IN_PROGRESS = "in_progress", "Em análise"
        DONE = "done", "Concluída (dados anonimizados)"
        PARTIAL = "partial", "Concluída parcialmente (retenção legal)"
        REJECTED = "rejected", "Indeferida"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                             related_name="deletion_requests", verbose_name="usuário")
    name = models.CharField("nome", max_length=150)
    email = models.EmailField("e-mail")
    reason = models.TextField("motivo / observações", blank=True)
    status = models.CharField("status", max_length=20, choices=Status.choices, default=Status.PENDING)
    response = models.TextField("resposta ao titular", blank=True)
    created_at = models.DateTimeField("recebida em", auto_now_add=True)
    resolved_at = models.DateTimeField("concluída em", null=True, blank=True)
    resolved_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="+", verbose_name="responsável")

    class Meta:
        verbose_name = "solicitação de exclusão de dados"
        verbose_name_plural = "solicitações de exclusão de dados"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.name} <{self.email}> — {self.get_status_display()}"
