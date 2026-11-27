"""Armazenamento de mídia no PostgreSQL.

Usado em hospedagens serverless (Vercel), onde o disco é temporário: fotos, vídeos curtos e
documentos ficam na tabela `core_storedfile` e são servidos pela rota /media/.
"""
from __future__ import annotations

import mimetypes
from urllib.parse import quote

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import Storage
from django.utils.deconstruct import deconstructible


@deconstructible
class DatabaseStorage(Storage):
    def _model(self):
        from .models import StoredFile

        return StoredFile

    def _open(self, name, mode="rb"):
        obj = self._model().objects.filter(name=name).only("content").first()
        if obj is None:
            raise FileNotFoundError(name)
        return ContentFile(bytes(obj.content), name=name)

    def _save(self, name, content):
        if hasattr(content, "seek"):
            try:
                content.seek(0)
            except Exception:
                pass
        data = b"".join(content.chunks()) if hasattr(content, "chunks") else content.read()
        ctype = mimetypes.guess_type(name)[0] or "application/octet-stream"
        self._model().objects.update_or_create(
            name=name, defaults={"content": data, "size": len(data), "content_type": ctype})
        return name

    def exists(self, name):
        return self._model().objects.filter(name=name).exists()

    def delete(self, name):
        self._model().objects.filter(name=name).delete()

    def size(self, name):
        obj = self._model().objects.filter(name=name).only("size").first()
        if obj is None:
            raise FileNotFoundError(name)
        return obj.size

    def url(self, name):
        return f"{settings.MEDIA_URL}{quote(name)}"

    def get_modified_time(self, name):
        return self._model().objects.get(name=name).created_at
