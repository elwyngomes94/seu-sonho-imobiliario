import re

from django.http import Http404, HttpResponse
from django.views.decorators.http import require_GET

from .models import StoredFile

# Documentos de propostas só são baixados pelo painel (com permissão).
PRIVATE_PREFIXES = ("proposals/",)
RANGE_RE = re.compile(r"bytes=(\d*)-(\d*)")


@require_GET
def serve_db_media(request, path):
    if path.startswith(PRIVATE_PREFIXES):
        raise Http404
    obj = StoredFile.objects.filter(name=path).first()
    if obj is None:
        raise Http404
    data = bytes(obj.content)
    size = len(data)
    ctype = obj.content_type or "application/octet-stream"
    match = RANGE_RE.fullmatch(request.headers.get("Range", "").strip())
    if match and (match.group(1) or match.group(2)):
        # Suporte a Range: necessário para tocar vídeo no Safari/iPhone e para avançar o vídeo.
        if match.group(1):
            start = int(match.group(1))
            end = int(match.group(2)) if match.group(2) else size - 1
        else:
            start, end = max(0, size - int(match.group(2))), size - 1
        if start >= size:
            resp = HttpResponse(status=416)
            resp["Content-Range"] = f"bytes */{size}"
            return resp
        end = min(end, size - 1)
        response = HttpResponse(data[start:end + 1], status=206, content_type=ctype)
        response["Content-Range"] = f"bytes {start}-{end}/{size}"
    else:
        response = HttpResponse(data, content_type=ctype)
    response["Accept-Ranges"] = "bytes"
    response["Cache-Control"] = "public, max-age=604800, immutable"
    response["X-Content-Type-Options"] = "nosniff"
    if request.GET.get("download"):
        response["Content-Disposition"] = f'attachment; filename="{path.rsplit("/", 1)[-1]}"'
    return response
