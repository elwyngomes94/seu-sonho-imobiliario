"""Envio de notificações internas, e-mail (SMTP) e WhatsApp (WhatsApp Business Cloud API oficial da Meta)."""
from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request
from collections.abc import Iterable

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import EmailMultiAlternatives
from django.db.models import Q
from django.template.loader import render_to_string

from apps.core.validators import only_digits

from .models import Notification, OutboundMessage

logger = logging.getLogger(__name__)


# --------------------------------------------------------------------------- internas
def notify(users: Iterable, title: str, message: str = "", *, url: str = "", category: str = "system") -> int:
    objs = [Notification(recipient=u, title=title[:160], message=message, url=url[:255], category=category)
            for u in users if u is not None and u.is_active]
    Notification.objects.bulk_create(objs)
    return len(objs)


def admin_users():
    User = get_user_model()
    return User.objects.filter(is_active=True).filter(Q(is_superuser=True) | Q(role=User.Role.ADMIN))


def notify_admins(title: str, message: str = "", *, url: str = "", category: str = "system") -> int:
    return notify(admin_users(), title, message, url=url, category=category)


def notify_broker(broker, title: str, message: str = "", *, url: str = "", category: str = "system",
                  also_admins: bool = False, email: bool = True) -> int:
    """Notifica o corretor (painel + e-mail). Sem corretor definido, avisa os administradores."""
    if broker is None or broker.user is None:
        return notify_admins(title, message, url=url, category=category)
    n = notify([broker.user], title, message, url=url, category=category)
    if also_admins:
        n += notify_admins(title, message, url=url, category=category)
    if email and broker.email:
        send_email(broker.email, title, "notifications/emails/generic.txt",
                   {"title": title, "message": message, "url": f"{settings.SITE_URL}{url}" if url else ""})
    return n


# --------------------------------------------------------------------------- e-mail
def send_email(to: str | list[str], subject: str, template: str, context: dict | None = None) -> bool:
    recipients = [to] if isinstance(to, str) else list(to)
    recipients = [r for r in recipients if r and "@invalid.local" not in r]
    if not recipients:
        return False
    from apps.core.models import SiteSettings

    ctx = {"site": SiteSettings.load(), "SITE_URL": settings.SITE_URL, **(context or {})}
    text = render_to_string(template, ctx)
    html = None
    html_template = template.rsplit(".", 1)[0] + ".html"
    try:
        html = render_to_string(html_template, ctx)
    except Exception:
        html = render_to_string("notifications/emails/base.html", {**ctx, "body_text": text})
    msg = EmailMultiAlternatives(subject=subject, body=text, from_email=settings.DEFAULT_FROM_EMAIL, to=recipients)
    msg.attach_alternative(html, "text/html")
    try:
        msg.send()
    except Exception as exc:  # falha de SMTP não deve quebrar o fluxo do usuário
        logger.exception("Falha ao enviar e-mail para %s", recipients)
        OutboundMessage.objects.create(channel="email", to=", ".join(recipients), subject=subject, body=text,
                                       status=OutboundMessage.Status.FAILED, error=str(exc)[:2000])
        return False
    OutboundMessage.objects.create(channel="email", to=", ".join(recipients), subject=subject, body=text,
                                   status=OutboundMessage.Status.SENT)
    return True


# --------------------------------------------------------------------------- WhatsApp
def normalize_whatsapp(phone: str) -> str:
    digits = only_digits(phone)
    if digits and not digits.startswith("55") and len(digits) in (10, 11):
        digits = "55" + digits
    return digits


def _whatsapp_post(payload: dict) -> tuple[bool, str, str]:
    url = (f"https://graph.facebook.com/{settings.WHATSAPP_API_VERSION}/"
           f"{settings.WHATSAPP_PHONE_NUMBER_ID}/messages")
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"), method="POST",
        headers={"Authorization": f"Bearer {settings.WHATSAPP_ACCESS_TOKEN}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8") or "{}")
            msg_id = (data.get("messages") or [{}])[0].get("id", "")
            return True, msg_id, ""
    except urllib.error.HTTPError as exc:
        return False, "", exc.read().decode("utf-8", "ignore")[:2000]
    except Exception as exc:
        return False, "", str(exc)[:2000]


def send_whatsapp(phone: str, text: str, *, template: str = "", params: list[str] | None = None) -> bool:
    """Envia mensagem pela API oficial do WhatsApp Business.

    Mensagens iniciadas pela empresa exigem *templates aprovados* pela Meta. Se `template` for
    informado, envia o template com os parâmetros; caso contrário envia texto livre (permitido
    apenas dentro da janela de 24h de conversa iniciada pelo cliente).
    """
    to = normalize_whatsapp(phone)
    if not to:
        return False
    if not (settings.WHATSAPP_ENABLED and settings.WHATSAPP_PHONE_NUMBER_ID and settings.WHATSAPP_ACCESS_TOKEN):
        OutboundMessage.objects.create(channel="whatsapp", to=to, subject=template, body=text,
                                       status=OutboundMessage.Status.SKIPPED)
        return False
    if template:
        payload = {
            "messaging_product": "whatsapp", "to": to, "type": "template",
            "template": {
                "name": template, "language": {"code": settings.WHATSAPP_TEMPLATE_LANGUAGE},
                "components": [{"type": "body", "parameters": [{"type": "text", "text": p} for p in (params or [])]}],
            },
        }
    else:
        payload = {"messaging_product": "whatsapp", "to": to, "type": "text",
                   "text": {"preview_url": True, "body": text[:4096]}}
    ok, msg_id, error = _whatsapp_post(payload)
    OutboundMessage.objects.create(channel="whatsapp", to=to, subject=template, body=text,
                                   status=OutboundMessage.Status.SENT if ok else OutboundMessage.Status.FAILED,
                                   error=error, external_id=msg_id)
    if not ok:
        logger.warning("WhatsApp não enviado para %s: %s", to, error)
    return ok
