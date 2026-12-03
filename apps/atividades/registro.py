"""`registrar(request, ACAO, "descrição", objeto=...)` — nunca interrompe a ação principal (ACAO: chave de ACOES)."""

from __future__ import annotations

import ipaddress
import logging
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

logger = logging.getLogger("acessasus.atividades")


def ip_cliente(request) -> str | None:
    """IP de origem; só confia no X-Forwarded-For atrás do proxy HTTPS configurado (DJANGO_HTTPS=1)."""
    if request is None:
        return None
    valor = request.META.get("REMOTE_ADDR", "")
    if getattr(settings, "SECURE_PROXY_SSL_HEADER", None):
        encaminhado = request.META.get("HTTP_X_FORWARDED_FOR", "")
        if encaminhado:
            valor = encaminhado.split(",")[0].strip()
    try:
        return str(ipaddress.ip_address(valor))
    except ValueError:
        return None


def _orgao_do_objeto(objeto):
    for caminho in ("orgao", "projeto.orgao", "auditoria.projeto.orgao", "resultado.auditoria.projeto.orgao"):
        atual = objeto
        for parte in caminho.split("."):
            atual = getattr(atual, parte, None)
            if atual is None:
                break
        if atual is not None and atual.__class__.__name__ == "Orgao":
            return atual
    return None


def registrar(request, acao: str, descricao: str = "", *, objeto=None, usuario=None, orgao=None, rotulo: str = ""):
    from apps.contas.perfis import orgao_de

    from .models import RegistroAtividade

    try:
        if usuario is None and request is not None and getattr(request, "user", None) is not None and request.user.is_authenticated:
            usuario = request.user
        if orgao is None:
            orgao = (_orgao_do_objeto(objeto) if objeto is not None else None) or (orgao_de(usuario) if usuario else None)
        return RegistroAtividade.objects.create(
            usuario=usuario,
            usuario_rotulo=(rotulo or (usuario.get_username() if usuario else ""))[:254],
            orgao=orgao,
            acao=acao,
            descricao=descricao[:300],
            objeto_tipo=objeto.__class__.__name__ if objeto is not None else "",
            objeto_id=getattr(objeto, "pk", None),
            ip=ip_cliente(request),
        )
    except Exception:  # a trilha nunca derruba a operação
        logger.exception("falha ao registrar atividade acao=%s", acao)
        return None


def limpar_antigos(dias: int | None = None) -> int:
    from .models import RegistroAtividade

    dias = dias or settings.ATIVIDADES_RETENCAO_DIAS
    apagados, _ = RegistroAtividade.objects.filter(momento__lt=timezone.now() - timedelta(days=dias)).delete()
    return apagados
