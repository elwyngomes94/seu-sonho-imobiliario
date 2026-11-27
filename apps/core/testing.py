"""Fábricas simples para os testes automatizados."""
from __future__ import annotations

import datetime as dt
import io
import itertools
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from PIL import Image

_seq = itertools.count(1)


def image_file(name="foto.jpg", size=(800, 600), color=(11, 31, 58)) -> SimpleUploadedFile:
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, "JPEG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/jpeg")


def make_user(role="client", password="Senha@Forte123", **kw):
    User = get_user_model()
    n = next(_seq)
    kw.setdefault("email", f"user{n}@teste.com")
    kw.setdefault("first_name", f"Usuário{n}")
    return User.objects.create_user(password=password, role=role, is_staff=role == "admin", **kw)


def make_admin(**kw):
    return make_user(role="admin", is_superuser=True, **kw)


def make_broker(with_user=True, **kw):
    from apps.brokers.models import Broker

    n = next(_seq)
    user = make_user(role="broker", email=f"corretor{n}@teste.com") if with_user else None
    defaults = dict(full_name=f"Corretor {n} Silva", creci=f"{n:06d}-F", phone="(19) 99999-0000",
                    email=user.email if user else f"c{n}@teste.com", user=user)
    defaults.update(kw)
    return Broker.objects.create(**defaults)


def make_property(**kw):
    from apps.properties.models import Property

    defaults = dict(
        title="Apartamento de teste", property_type="apartamento", purpose="venda", price=Decimal("500000"),
        address="Rua A", number="10", neighborhood="Cambuí", city="Campinas", state="SP", zipcode="13000-000",
        total_area=Decimal("90"), built_area=Decimal("90"), bedrooms=3, suites=1, bathrooms=2, parking_spaces=2,
        description="Descrição de teste", status=Property.Status.PUBLISHED,
    )
    defaults.update(kw)
    if "broker" not in defaults:
        defaults["broker"] = make_broker()
    return Property.objects.create(**defaults)


def next_business_day(days_ahead: int = 2) -> dt.date:
    from django.conf import settings

    day = timezone.localdate() + dt.timedelta(days=days_ahead)
    while day.weekday() not in settings.VISIT_WEEKDAYS:
        day += dt.timedelta(days=1)
    return day
