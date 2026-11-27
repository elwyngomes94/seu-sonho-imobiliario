from django.core.management.base import BaseCommand

from apps.properties.models import Property
from apps.videos.services import generate_for_property, is_outdated


class Command(BaseCommand):
    help = "Gera os vídeos automáticos dos imóveis publicados (somente os que faltam ou estão desatualizados)."

    def add_arguments(self, parser):
        parser.add_argument("--force", action="store_true", help="Regera todos.")
        parser.add_argument("--limit", type=int, default=0)

    def handle(self, *args, **opts):
        qs = Property.objects.public().prefetch_related("photos", "features").select_related("broker")
        done = 0
        for prop in qs:
            if not prop.photos.exists() or (not opts["force"] and not is_outdated(prop)):
                continue
            video = generate_for_property(prop, force=opts["force"])
            self.stdout.write(f"{prop.code}: {video.get_status_display()} {video.error[:120]}")
            done += 1
            if opts["limit"] and done >= opts["limit"]:
                break
        self.stdout.write(self.style.SUCCESS(f"{done} vídeo(s) processado(s)."))
