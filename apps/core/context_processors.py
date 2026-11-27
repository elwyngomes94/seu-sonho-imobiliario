from django.conf import settings

from .models import SiteSettings
from .permissions import get_broker, is_admin


def site(request):
    site_settings = SiteSettings.load()
    user = getattr(request, "user", None)
    unread = 0
    if user is not None and user.is_authenticated:
        unread = user.notifications.filter(is_read=False).count()
    compare_ids = request.session.get("compare", []) if hasattr(request, "session") else []
    return {
        "site": site_settings,
        "SITE_URL": settings.SITE_URL,
        "GA_ID": site_settings.google_analytics_id or settings.GOOGLE_ANALYTICS_ID,
        "GSC_VERIFICATION": site_settings.google_site_verification or settings.GOOGLE_SITE_VERIFICATION,
        "unread_notifications": unread,
        "compare_ids": compare_ids,
        "user_is_admin": is_admin(user),
        "user_broker": get_broker(user),
    }
