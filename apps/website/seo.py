"""Dados estruturados (schema.org) para imóveis e para a imobiliária."""
from __future__ import annotations

from django.conf import settings

from apps.core.models import SiteSettings


def organization_ld(request) -> dict:
    site = SiteSettings.load()
    data = {
        "@context": "https://schema.org",
        "@type": "RealEstateAgent",
        "name": site.company_name,
        "slogan": site.slogan,
        "url": settings.SITE_URL,
        "logo": f"{settings.SITE_URL}/static/img/logo.svg",
        "telephone": site.phone or None,
        "email": site.email or None,
        "address": {
            "@type": "PostalAddress", "streetAddress": site.address or None, "addressLocality": site.city or None,
            "addressRegion": site.state or None, "addressCountry": "BR",
        },
        "sameAs": [u for u in (site.instagram, site.facebook, site.linkedin, site.youtube, site.tiktok) if u],
    }
    return data


def property_ld(request, prop, photos) -> dict:
    images = [request.build_absolute_uri(p.image.url) for p in photos[:10]]
    offer = {
        "@type": "Offer",
        "price": str(prop.price),
        "priceCurrency": "BRL",
        "availability": "https://schema.org/InStock" if prop.status == "published"
        else "https://schema.org/LimitedAvailability",
        "businessFunction": "http://purl.org/goodrelations/v1#LeaseOut" if prop.is_rent
        else "http://purl.org/goodrelations/v1#Sell",
    }
    accommodation_type = "Apartment" if prop.property_type in ("apartamento", "cobertura") else (
        "House" if prop.property_type in ("casa", "sobrado", "casa_condominio") else "Place")
    return {
        "@context": "https://schema.org",
        "@type": "RealEstateListing",
        "name": prop.title,
        "description": prop.seo_description,
        "url": prop.absolute_url,
        "identifier": prop.code,
        "datePosted": prop.published_at.date().isoformat() if prop.published_at else None,
        "image": images,
        "offers": offer,
        "about": {
            "@type": accommodation_type,
            "numberOfRooms": prop.bedrooms or None,
            "numberOfBathroomsTotal": prop.bathrooms or None,
            "floorSize": {"@type": "QuantitativeValue", "value": float(prop.main_area), "unitCode": "MTK"},
            "address": {"@type": "PostalAddress", "addressLocality": prop.city, "addressRegion": prop.state,
                        "addressCountry": "BR"},
        },
    }
