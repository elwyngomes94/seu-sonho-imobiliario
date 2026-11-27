from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.sitemaps.views import sitemap
from django.urls import include, path

from apps.website.sitemaps import sitemaps
from apps.website.views import robots_txt

admin.site.site_header = "SEU SONHO IMOBILIÁRIO — Administração técnica"
admin.site.site_title = "SEU SONHO IMOBILIÁRIO"
admin.site.index_title = "Administração"

urlpatterns = [
    path("django-admin/", admin.site.urls),
    path("conta/", include("apps.accounts.urls")),
    path("minha-conta/", include("apps.clients.urls")),
    path("painel/", include("config.panel_urls")),
    path("api/v1/", include("config.api_urls")),
    path("sitemap.xml", sitemap, {"sitemaps": sitemaps}, name="django.contrib.sitemaps.views.sitemap"),
    path("robots.txt", robots_txt, name="robots_txt"),
    path("", include("apps.website.urls")),
]

if settings.MEDIA_STORAGE == "database":
    from django.urls import re_path

    from apps.core.media_views import serve_db_media

    urlpatterns.insert(0, re_path(r"^media/(?P<path>.+)$", serve_db_media, name="db_media"))
elif settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

handler404 = "apps.website.views.error_404"
handler500 = "apps.website.views.error_500"
