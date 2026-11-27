from __future__ import annotations

import builtins

from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify

from apps.core.images import process_photo, unique_upload_path
from apps.core.models import TimeStampedModel
from apps.core.validators import validate_cep, validate_image_file, validate_video_file


class PropertyType(models.TextChoices):
    CASA = "casa", "Casa"
    APARTAMENTO = "apartamento", "Apartamento"
    COBERTURA = "cobertura", "Cobertura"
    SOBRADO = "sobrado", "Sobrado"
    CONDOMINIO = "casa_condominio", "Casa em condomínio"
    TERRENO = "terreno", "Terreno"
    COMERCIAL = "comercial", "Imóvel comercial"
    SALA = "sala", "Sala comercial"
    GALPAO = "galpao", "Galpão"
    RURAL = "rural", "Chácara / Sítio"


COMMERCIAL_TYPES = {PropertyType.COMERCIAL, PropertyType.SALA, PropertyType.GALPAO}


class Purpose(models.TextChoices):
    VENDA = "venda", "Venda"
    ALUGUEL = "aluguel", "Aluguel"


class Feature(models.Model):
    name = models.CharField("nome", max_length=80, unique=True)
    slug = models.SlugField(max_length=90, unique=True, blank=True)
    icon = models.CharField("ícone (Bootstrap Icons)", max_length=40, default="check2",
                            help_text="Nome do ícone em icons.getbootstrap.com, ex.: water, tree, shield-check")

    class Meta:
        verbose_name = "característica"
        verbose_name_plural = "características"
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)[:90]
        super().save(*args, **kwargs)


class Owner(TimeStampedModel):
    """Proprietário do imóvel (dados internos, nunca exibidos no site)."""

    name = models.CharField("nome", max_length=150)
    document = models.CharField("CPF/CNPJ", max_length=20, blank=True)
    phone = models.CharField("telefone", max_length=20, blank=True)
    whatsapp = models.CharField("WhatsApp", max_length=20, blank=True)
    email = models.EmailField("e-mail", blank=True)
    notes = models.TextField("observações", blank=True)

    class Meta:
        verbose_name = "proprietário"
        verbose_name_plural = "proprietários"
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class PropertyQuerySet(models.QuerySet):
    def public(self):
        return self.filter(status__in=Property.PUBLIC_STATUSES)

    def available(self):
        return self.filter(status=Property.Status.PUBLISHED)

    def with_cover(self):
        return self.select_related("broker").prefetch_related("photos")


def video_upload_path(instance, filename):
    return unique_upload_path(f"properties/videos/{instance.code or 'novo'}", filename)


class Property(TimeStampedModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Em cadastro"
        PENDING = "pending", "Aguardando aprovação"
        PUBLISHED = "published", "Publicado"
        RESERVED = "reserved", "Reservado"
        SOLD = "sold", "Vendido"
        RENTED = "rented", "Alugado"
        INACTIVE = "inactive", "Inativo"

    PUBLIC_STATUSES = [Status.PUBLISHED, Status.RESERVED]
    CODE_PREFIX = "SSI"

    code = models.CharField("código", max_length=12, unique=True, null=True, blank=True, editable=False)
    slug = models.SlugField("URL amigável", max_length=220, unique=True, null=True, blank=True, editable=False)
    title = models.CharField("título do anúncio", max_length=160)
    property_type = models.CharField("tipo de imóvel", max_length=20, choices=PropertyType.choices, db_index=True)
    purpose = models.CharField("finalidade", max_length=10, choices=Purpose.choices, db_index=True)
    price = models.DecimalField("valor (R$)", max_digits=14, decimal_places=2,
                                validators=[MinValueValidator(Decimal("0"))])
    condo_fee = models.DecimalField("condomínio (R$/mês)", max_digits=10, decimal_places=2, null=True, blank=True)
    iptu = models.DecimalField("IPTU (R$/ano)", max_digits=10, decimal_places=2, null=True, blank=True)
    accepts_financing = models.BooleanField("aceita financiamento", default=False)
    accepts_exchange = models.BooleanField("aceita permuta", default=False)

    address = models.CharField("endereço", max_length=200)
    number = models.CharField("número", max_length=20, blank=True)
    complement = models.CharField("complemento", max_length=80, blank=True)
    neighborhood = models.CharField("bairro", max_length=100, db_index=True)
    city = models.CharField("cidade", max_length=100, db_index=True)
    state = models.CharField("estado (UF)", max_length=2)
    zipcode = models.CharField("CEP", max_length=9, validators=[validate_cep])
    show_exact_address = models.BooleanField("exibir endereço completo no site", default=False)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)

    total_area = models.DecimalField("área total (m²)", max_digits=10, decimal_places=2,
                                     validators=[MinValueValidator(Decimal("0"))])
    built_area = models.DecimalField("área construída (m²)", max_digits=10, decimal_places=2, default=0,
                                     validators=[MinValueValidator(Decimal("0"))])
    bedrooms = models.PositiveSmallIntegerField("quartos", default=0)
    suites = models.PositiveSmallIntegerField("suítes", default=0)
    bathrooms = models.PositiveSmallIntegerField("banheiros", default=0)
    parking_spaces = models.PositiveSmallIntegerField("vagas de garagem", default=0)
    has_pool = models.BooleanField("piscina", default=False)
    is_furnished = models.BooleanField("mobiliado", default=False)

    description = models.TextField("descrição")
    features = models.ManyToManyField(Feature, verbose_name="características", blank=True, related_name="properties")
    video_url = models.URLField("vídeo (YouTube/Vimeo)", blank=True)
    video_file = models.FileField("vídeo (arquivo)", upload_to=video_upload_path, blank=True,
                                  validators=[validate_video_file])
    virtual_tour_url = models.URLField("tour virtual", blank=True)

    broker = models.ForeignKey("brokers.Broker", verbose_name="corretor responsável", null=True,
                               on_delete=models.SET_NULL, related_name="properties")
    owner = models.ForeignKey(Owner, verbose_name="proprietário", null=True, blank=True,
                              on_delete=models.SET_NULL, related_name="properties")
    status = models.CharField("status", max_length=12, choices=Status.choices, default=Status.DRAFT, db_index=True)
    is_featured = models.BooleanField("destaque na página inicial", default=False, db_index=True)
    published_at = models.DateTimeField("publicado em", null=True, blank=True, db_index=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="+", verbose_name="cadastrado por")
    views_count = models.PositiveIntegerField("visualizações", default=0)
    meta_title = models.CharField("meta título (SEO)", max_length=70, blank=True)
    meta_description = models.CharField("meta descrição (SEO)", max_length=160, blank=True)

    objects = PropertyQuerySet.as_manager()

    class Meta:
        verbose_name = "imóvel"
        verbose_name_plural = "imóveis"
        ordering = ["-published_at", "-created_at"]
        indexes = [
            models.Index(fields=["status", "purpose", "property_type"]),
            models.Index(fields=["city", "neighborhood"]),
            models.Index(fields=["price"]),
        ]

    def __str__(self) -> str:
        return f"{self.code} — {self.title}" if self.code else self.title

    # ------------------------------------------------------------------ save
    def build_slug(self) -> str:
        parts = [self.get_property_type_display(), self.get_purpose_display()]
        if self.bedrooms:
            parts.append(f"{self.bedrooms} quartos")
        parts += [self.neighborhood, self.city, self.code]
        return slugify(" ".join(p for p in parts if p))[:215]

    def save(self, *args, **kwargs):
        if self.status in self.PUBLIC_STATUSES and not self.published_at:
            self.published_at = timezone.now()
        self.state = (self.state or "").upper()
        if not self.pk:
            super().save(*args, **kwargs)
            self.code = f"{self.CODE_PREFIX}{self.pk:05d}"
            self.slug = self.build_slug()
            super().save(update_fields=["code", "slug"])
            return
        if self.code:
            self.slug = self.build_slug()
        super().save(*args, **kwargs)

    # --------------------------------------------------------------- helpers
    def get_absolute_url(self) -> str:
        return reverse("website:property_detail", kwargs={"slug": self.slug})

    def get_short_url(self) -> str:
        return reverse("website:property_short", kwargs={"code": self.code})

    @builtins.property
    def absolute_short_url(self) -> str:
        return f"{settings.SITE_URL}{self.get_short_url()}"

    @builtins.property
    def absolute_url(self) -> str:
        return f"{settings.SITE_URL}{self.get_absolute_url()}"

    @builtins.property
    def is_public(self) -> bool:
        return self.status in self.PUBLIC_STATUSES

    @builtins.property
    def is_rent(self) -> bool:
        return self.purpose == Purpose.ALUGUEL

    @builtins.property
    def main_area(self) -> Decimal:
        return self.built_area or self.total_area

    @builtins.property
    def cover(self):
        photos = list(self.photos.all())
        for p in photos:
            if p.is_cover:
                return p
        return photos[0] if photos else None

    @builtins.property
    def public_address(self) -> str:
        if self.show_exact_address:
            street = f"{self.address}, {self.number}".strip(", ") if self.number else self.address
            return f"{street} — {self.neighborhood}, {self.city}/{self.state}"
        return f"{self.neighborhood}, {self.city}/{self.state}"

    @builtins.property
    def full_address(self) -> str:
        parts = [self.address, self.number, self.complement, self.neighborhood, f"{self.city}/{self.state}",
                 self.zipcode]
        return ", ".join(p for p in parts if p)

    @builtins.property
    def price_per_m2(self) -> Decimal | None:
        area = self.main_area
        if self.purpose == Purpose.VENDA and area and area > 0:
            return (self.price / area).quantize(Decimal("1"))
        return None

    @builtins.property
    def seo_title(self) -> str:
        if self.meta_title:
            return self.meta_title
        return f"{self.get_property_type_display()} para {self.get_purpose_display().lower()} em " \
               f"{self.neighborhood}, {self.city} — {self.code}"

    @builtins.property
    def seo_description(self) -> str:
        if self.meta_description:
            return self.meta_description
        bits = []
        if self.bedrooms:
            bits.append(f"{self.bedrooms} quartos")
        if self.suites:
            bits.append(f"{self.suites} suíte(s)")
        if self.parking_spaces:
            bits.append(f"{self.parking_spaces} vaga(s)")
        bits.append(f"{self.main_area:.0f} m²")
        return f"{self.title}. {', '.join(bits)}. {self.description[:80]}"[:160]

    @builtins.property
    def video_embed_url(self) -> str:
        url = self.video_url or ""
        if "youtube.com/watch" in url and "v=" in url:
            vid = url.split("v=")[1].split("&")[0]
            return f"https://www.youtube-nocookie.com/embed/{vid}"
        if "youtu.be/" in url:
            vid = url.split("youtu.be/")[1].split("?")[0]
            return f"https://www.youtube-nocookie.com/embed/{vid}"
        if "vimeo.com/" in url:
            vid = url.rstrip("/").split("/")[-1]
            return f"https://player.vimeo.com/video/{vid}"
        return ""

    def similar(self, limit: int = 4):
        low, high = self.price * Decimal("0.7"), self.price * Decimal("1.3")
        base = Property.objects.public().exclude(pk=self.pk).filter(purpose=self.purpose).with_cover()
        qs = base.filter(property_type=self.property_type, city__iexact=self.city, price__range=(low, high))
        result = list(qs[:limit])
        if len(result) < limit:
            extra = base.filter(property_type=self.property_type).exclude(pk__in=[p.pk for p in result])
            result += list(extra[: limit - len(result)])
        return result


def photo_upload_path(instance, filename):
    code = instance.property.code if instance.property_id else "novo"
    return unique_upload_path(f"properties/{code}", filename)


def thumb_upload_path(instance, filename):
    code = instance.property.code if instance.property_id else "novo"
    return unique_upload_path(f"properties/{code}/thumbs", filename)


class PropertyPhoto(models.Model):
    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name="photos", verbose_name="imóvel")
    image = models.ImageField("fotografia", upload_to=photo_upload_path, validators=[validate_image_file])
    thumbnail = models.ImageField("miniatura", upload_to=thumb_upload_path, blank=True, editable=False)
    caption = models.CharField("legenda", max_length=140, blank=True)
    order = models.PositiveIntegerField("ordem", default=0)
    is_cover = models.BooleanField("capa", default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "fotografia"
        verbose_name_plural = "fotografias"
        ordering = ["-is_cover", "order", "pk"]

    def __str__(self) -> str:
        return f"Foto {self.pk} de {self.property.code}"

    def save(self, *args, **kwargs):
        process_photo(self, "image", "thumbnail")
        super().save(*args, **kwargs)
        if self.is_cover:
            PropertyPhoto.objects.filter(property_id=self.property_id).exclude(pk=self.pk).update(is_cover=False)

    def delete(self, *args, **kwargs):
        storage_files = [self.image, self.thumbnail]
        result = super().delete(*args, **kwargs)
        for f in storage_files:
            if f:
                f.storage.delete(f.name)
        return result

    @builtins.property
    def thumb_url(self) -> str:
        return self.thumbnail.url if self.thumbnail else self.image.url


class PropertyView(models.Model):
    """Visualização de imóvel — base para 'imóveis mais vistos' e histórico do cliente."""

    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name="page_views")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                             related_name="property_views")
    session_key = models.CharField(max_length=40, blank=True)
    viewed_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "visualização"
        verbose_name_plural = "visualizações"
        ordering = ["-viewed_at"]

    def __str__(self) -> str:
        return f"{self.property_id} em {self.viewed_at:%d/%m/%Y %H:%M}"
