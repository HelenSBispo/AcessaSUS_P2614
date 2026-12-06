"""Etapas obrigatórias depois do login: aceite do termo de uso (LGPD) e, na fase 2FA, a verificação em duas etapas."""

from django.conf import settings
from django.shortcuts import redirect
from django.urls import reverse

LIVRES = ("/static/", "/media/", "/saude/", "/admin/", "/termos/", "/contas/sair/", "/contas/termo/", "/contas/duas-etapas/", "/demo/")


class AcessoObrigatorioMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        usuario = getattr(request, "user", None)
        if usuario is not None and usuario.is_authenticated and not request.path.startswith(LIVRES):
            destino = self._pendencia(request, usuario)
            if destino:
                return redirect(f"{reverse(destino)}?next={request.get_full_path()}")
        return self.get_response(request)

    @staticmethod
    def _pendencia(request, usuario):
        if settings.EXIGIR_ACEITE_TERMO and request.session.get("termo_aceito") != settings.TERMO_VERSAO:
            from .models import AceiteTermo

            if not AceiteTermo.objects.filter(usuario=usuario, versao=settings.TERMO_VERSAO).exists():
                return "contas:termo"
            request.session["termo_aceito"] = settings.TERMO_VERSAO
        from .dois_fatores import exige_configuracao

        if exige_configuracao(request, usuario):
            return "contas:configurar_2fa"
        return None
