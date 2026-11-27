from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST
from django.views.generic import ListView

from apps.core.permissions import AdminRequiredMixin, PanelAccessMixin
from apps.core.utils import safe_next

from .models import Notification, OutboundMessage


class NotificationListView(PanelAccessMixin, ListView):
    template_name = "panel/notifications/list.html"
    context_object_name = "notifications"
    paginate_by = 30

    def get_queryset(self):
        qs = Notification.objects.filter(recipient=self.request.user)
        if self.request.GET.get("unread") == "1":
            qs = qs.filter(is_read=False)
        return qs


@login_required
def open_notification(request, pk):
    n = get_object_or_404(Notification, pk=pk, recipient=request.user)
    if not n.is_read:
        n.is_read = True
        n.save(update_fields=["is_read"])
    target = n.url if n.url.startswith("/") and not n.url.startswith("//") else "/painel/notificacoes/"
    return redirect(target)


@login_required
@require_POST
def mark_all_read(request):
    count = Notification.objects.filter(recipient=request.user, is_read=False).update(is_read=True)
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return JsonResponse({"ok": True, "updated": count})
    return redirect(safe_next(request, "/painel/notificacoes/"))


@login_required
def unread_feed(request):
    """Feed leve para atualizar o sino de notificações sem recarregar a página."""
    qs = Notification.objects.filter(recipient=request.user, is_read=False)
    items = [{"id": n.pk, "title": n.title, "message": n.message[:140], "category": n.category,
              "created_at": n.created_at.isoformat()} for n in qs[:8]]
    return JsonResponse({"count": qs.count(), "items": items})


class OutboundMessageListView(AdminRequiredMixin, ListView):
    template_name = "panel/notifications/outbound.html"
    context_object_name = "messages_log"
    paginate_by = 50
    queryset = OutboundMessage.objects.all()
