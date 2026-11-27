from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from apps.brokers.models import Broker
from apps.properties.models import Property


class StaticSitemap(Sitemap):
    priority = 0.6
    changefreq = "weekly"

    def items(self):
        return ["website:home", "website:search", "website:brokers", "website:about", "website:sell",
                "website:buy", "website:contact", "website:privacy", "website:terms"]

    def location(self, item):
        return reverse(item)


class PropertySitemap(Sitemap):
    priority = 0.9
    changefreq = "daily"

    def items(self):
        return Property.objects.public().order_by("-updated_at")

    def lastmod(self, obj):
        return obj.updated_at


class BrokerSitemap(Sitemap):
    priority = 0.5
    changefreq = "monthly"

    def items(self):
        return Broker.objects.active().filter(show_on_website=True)

    def lastmod(self, obj):
        return obj.updated_at


sitemaps = {"static": StaticSitemap, "imoveis": PropertySitemap, "corretores": BrokerSitemap}
