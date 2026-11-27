from django.utils.http import url_has_allowed_host_and_scheme


def safe_next(request, default: str) -> str:
    """Retorna o parâmetro `next` apenas se apontar para este site (evita open redirect)."""
    candidate = request.POST.get("next") or request.GET.get("next")
    if candidate and url_has_allowed_host_and_scheme(candidate, {request.get_host()}, request.is_secure()):
        return candidate
    return default
