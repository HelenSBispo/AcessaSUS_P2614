"""Verificação em duas etapas por TOTP (RFC 6238) e códigos de recuperação.

- Código de 6 dígitos a cada 30 s, aceitando o intervalo anterior e o seguinte (relógio do celular adiantado/atrasado).
- O mesmo código não é aceito duas vezes (`ultimo_passo`).
- 10 códigos de recuperação de uso único, guardados só como hash SHA-256.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import struct
import time
from urllib.parse import quote, urlencode

from django.conf import settings
from django.utils import timezone

EMISSOR = "AcessaSUS"
INTERVALO = 30
DIGITOS = 6


def gerar_segredo() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def _chave(segredo: str) -> bytes:
    return base64.b32decode(segredo + "=" * (-len(segredo) % 8), casefold=True)


def passo_atual(momento: float | None = None) -> int:
    return int((time.time() if momento is None else momento) // INTERVALO)


def codigo_totp(segredo: str, passo: int) -> str:
    digest = hmac.new(_chave(segredo), struct.pack(">Q", passo), hashlib.sha1).digest()
    deslocamento = digest[-1] & 0x0F
    numero = struct.unpack(">I", digest[deslocamento : deslocamento + 4])[0] & 0x7FFFFFFF
    return str(numero % 10**DIGITOS).zfill(DIGITOS)


def _normalizar(codigo: str) -> str:
    return "".join(c for c in (codigo or "") if c.isalnum()).lower()


def codigo_valido(segredo: str, codigo: str, *, apos_passo: int = 0) -> int | None:
    """Devolve o passo aceito (para gravar em ultimo_passo) ou None."""
    codigo = _normalizar(codigo)
    if len(codigo) != DIGITOS or not codigo.isdigit():
        return None
    atual = passo_atual()
    for passo in (atual - 1, atual, atual + 1):
        if passo > apos_passo and hmac.compare_digest(codigo_totp(segredo, passo), codigo):
            return passo
    return None


def verificar(registro, codigo: str) -> bool:
    passo = codigo_valido(registro.segredo, codigo, apos_passo=registro.ultimo_passo)
    if passo is None:
        return False
    registro.ultimo_passo = passo
    registro.save(update_fields=["ultimo_passo"])
    return True


def _hash(codigo: str) -> str:
    return hashlib.sha256(_normalizar(codigo).encode()).hexdigest()


def gerar_codigos_recuperacao(registro, quantidade: int = 10) -> list[str]:
    alfabeto = "abcdefghjkmnpqrstuvwxyz23456789"  # sem caracteres ambíguos (0/o, 1/l/i)

    def bloco() -> str:
        return "".join(secrets.choice(alfabeto) for _ in range(4))

    codigos = [f"{bloco()}-{bloco()}" for _ in range(quantidade)]
    registro.codigos_recuperacao = [_hash(c) for c in codigos]
    registro.save(update_fields=["codigos_recuperacao"])
    return codigos


def usar_codigo_recuperacao(registro, codigo: str) -> bool:
    alvo = _hash(codigo)
    for guardado in registro.codigos_recuperacao:
        if hmac.compare_digest(guardado, alvo):
            registro.codigos_recuperacao = [c for c in registro.codigos_recuperacao if c != guardado]
            registro.save(update_fields=["codigos_recuperacao"])
            return True
    return False


def ativar(usuario, segredo: str, codigo: str):
    """Confirma a configuração com um código do aplicativo. Devolve (registro, códigos) ou (None, [])."""
    from .models import DoisFatores

    passo = codigo_valido(segredo, codigo)
    if passo is None:
        return None, []
    registro, _ = DoisFatores.objects.update_or_create(
        usuario=usuario, defaults={"segredo": segredo, "ativo": True, "confirmado_em": timezone.now(), "ultimo_passo": passo}
    )
    return registro, gerar_codigos_recuperacao(registro)


def uri_provisionamento(segredo: str, conta: str) -> str:
    rotulo = quote(f"{EMISSOR}:{conta}")
    return f"otpauth://totp/{rotulo}?" + urlencode({"secret": segredo, "issuer": EMISSOR, "digits": DIGITOS, "period": INTERVALO})


def qr_svg(uri: str) -> str:
    import segno

    return segno.make(uri, error="m").svg_inline(scale=5, dark="#000", light="#fff")


def ativo_para(usuario) -> bool:
    registro = getattr(usuario, "dois_fatores", None)
    return bool(registro and registro.ativo)


def obrigatoria_para(usuario) -> bool:
    from .perfis import GESTOR_TI, perfil_de

    if settings.DOIS_FATORES_GESTOR != "obrigatoria":
        return False
    return usuario.is_superuser or perfil_de(usuario) == GESTOR_TI


def exige_configuracao(request, usuario) -> bool:
    return obrigatoria_para(usuario) and not ativo_para(usuario)


def segredo_formatado(segredo: str) -> str:
    return " ".join(segredo[i : i + 4] for i in range(0, len(segredo), 4))
