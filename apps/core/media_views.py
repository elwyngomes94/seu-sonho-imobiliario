from django.http import Http404, HttpResponse
from django.views.decorators.http import require_GET

from .models import StoredFile

# Documentos de propostas só são baixados pelo painel (com permissão).
PRIVATE_PREFIXES = ("proposals/",)


@require_GET
def serve_db_media(request, path):
    if path.startswith(PRIVATE_PREFIXES):
        raise Http404
    obj = StoredFile.objects.filter(name=path).first()
    if obj is None:
        raise Http404
    response = HttpResponse(bytes(obj.content), content_type=obj.content_type or "application/octet-stream")
    response["Content-Length"] = str(obj.size)
    response["Cache-Control"] = "public, max-age=604800, immutable"
    response["X-Content-Type-Options"] = "nosniff"
    return response
