"""Cabeçalhos de segurança: Content-Security-Policy com nonce por requisição e Permissions-Policy.

Scripts só de arquivos do próprio site ou com o nonce da página; nada de fontes externas,
frames ou plugins. Estilos inline continuam permitidos (barras de progresso usam style="width:...").
"""

import secrets

CSP = (
    "default-src 'self'; "
    "script-src 'self' 'nonce-{nonce}'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; "
    "font-src 'self'; "
    "connect-src 'self'; "
    "form-action 'self'; "
    "frame-ancestors 'none'; "
    "base-uri 'self'; "
    "object-src 'none'"
)
PERMISSOES = "camera=(), microphone=(), geolocation=(), payment=(), usb=(), interest-cohort=()"


class CabecalhosSegurancaMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.csp_nonce = secrets.token_urlsafe(16)
        resposta = self.get_response(request)
        if not request.path.startswith("/admin/"):  # o admin do Django tem os próprios scripts
            resposta.headers.setdefault("Content-Security-Policy", CSP.format(nonce=request.csp_nonce))
        resposta.headers.setdefault("Permissions-Policy", PERMISSOES)
        resposta.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
        return resposta
