"""Verificação automática de acessibilidade com axe-core num navegador sem interface (ADR-12).

O resultado é uma SUGESTÃO para o auditor: ferramentas automáticas encontram cerca de um terço das
barreiras, e "nenhum problema detectado" não significa "conforme". Nada é registrado no checklist
sem a decisão do auditor.

Segurança (SSRF): o servidor abre URLs informadas por usuários. Antes de navegar, e em cada recurso que
a página tenta carregar, o endereço de destino é resolvido e recusado se for interno (rede privada,
loopback, link-local — inclusive o 169.254.169.254 de metadados de nuvem —, multicast ou reservado).
"""

from __future__ import annotations

import ipaddress
import json
import logging
import re
import socket
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

from django.conf import settings
from django.utils import timezone

logger = logging.getLogger("acessasus.verificacao")

TAGS_WCAG = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]
IMPACTOS = {"critical": "crítico", "serious": "grave", "moderate": "moderado", "minor": "leve"}
MAX_ELEMENTOS = 10


class UrlNaoPermitida(ValueError):
    pass


def ferramenta_disponivel() -> bool:
    try:
        import axe_playwright_python.sync_playwright  # noqa: F401
        import playwright.sync_api  # noqa: F401
    except Exception:  # ImportError ou biblioteca nativa ausente
        return False
    return True


def _endereco_interno(ip: str) -> bool:
    endereco = ipaddress.ip_address(ip)
    if isinstance(endereco, ipaddress.IPv6Address) and endereco.ipv4_mapped:
        endereco = endereco.ipv4_mapped
    return (
        endereco.is_private
        or endereco.is_loopback
        or endereco.is_link_local
        or endereco.is_multicast
        or endereco.is_reserved
        or endereco.is_unspecified
    )


def resolver(host: str, porta: int | None) -> set[str]:
    """Endereços IP do host (ponto único de DNS, substituível nos testes sem afetar o banco)."""
    return {info[4][0] for info in socket.getaddrinfo(host, porta or None, proto=socket.IPPROTO_TCP)}


def validar_url_publica(url: str) -> str:
    """Recusa esquemas diferentes de http/https e hosts que resolvem para endereços internos."""
    partes = urlsplit(url)
    if partes.scheme not in ("http", "https") or not partes.hostname:
        raise UrlNaoPermitida("Só é possível verificar endereços http ou https.")
    if settings.VERIFICACAO_PERMITIR_REDE_LOCAL:
        return url
    try:
        enderecos = resolver(partes.hostname, partes.port)
    except socket.gaierror as erro:
        raise UrlNaoPermitida(f"Não foi possível encontrar o endereço {partes.hostname}.") from erro
    if not enderecos or any(_endereco_interno(ip) for ip in enderecos):
        raise UrlNaoPermitida("Por segurança, endereços da rede interna não podem ser verificados.")
    return url


def codigos_das_tags(tags: list[str]) -> list[str]:
    """wcag111 → 1.1.1; wcag1410 → 1.4.10; wcag258 → 2.5.8 (ignora wcag2aa, wcag21a etc.)."""
    codigos = []
    for tag in tags:
        m = re.fullmatch(r"wcag(\d)(\d)(\d{1,2})", tag)
        if m:
            codigos.append(f"{m.group(1)}.{m.group(2)}.{int(m.group(3))}")
    return codigos


def simplificar(violacao: dict) -> dict:
    nos = violacao.get("nodes", [])
    return {
        "regra": violacao.get("id", ""),
        "impacto": IMPACTOS.get(violacao.get("impact") or "", violacao.get("impact") or ""),
        "ajuda": violacao.get("help", ""),
        "descricao": violacao.get("description", ""),
        "url_ajuda": violacao.get("helpUrl", ""),
        "wcag": codigos_das_tags(violacao.get("tags", [])),
        "n_elementos": len(nos),
        "elementos": [
            {
                "alvo": " ".join(str(t) for t in no.get("target", [])),
                "html": (no.get("html") or "")[:300],
                "resumo": (no.get("failureSummary") or "")[:500],
            }
            for no in nos[:MAX_ELEMENTOS]
        ],
    }


def _bloquear_internos(rota) -> None:
    try:
        validar_url_publica(rota.request.url)
    except UrlNaoPermitida:
        rota.abort("blockedbyclient")
        return
    rota.continue_()


@lru_cache(maxsize=1)
def traducao_axe() -> dict:
    """Tradução oficial pt-BR das regras do axe-core (apps/auditorias/axe_locales, MPL-2.0)."""
    caminho = Path(__file__).resolve().parent / "axe_locales" / "pt_BR.json"
    return json.loads(caminho.read_text(encoding="utf-8"))


def e_pagina_demo(url: str) -> bool:
    """Página com barreiras conhecidas servida pelo próprio sistema no modo de demonstração."""
    if not getattr(settings, "ACESSASUS_MODO_DEMO", False):
        return False
    from django.urls import reverse

    partes = urlsplit(url)
    return partes.path == reverse("pagina_demo") and partes.scheme in ("http", "https")


def validar_destino(url: str) -> str:
    """Aceita a página de demonstração interna; qualquer outra URL passa pela proteção contra SSRF."""
    return url if e_pagina_demo(url) else validar_url_publica(url)


def _rodar_axe(pagina) -> dict:
    """Injeta o axe-core com a tradução pt-BR e devolve a resposta bruta."""
    from axe_playwright_python.sync_playwright import Axe

    pagina.evaluate(Axe().axe_script)
    pagina.evaluate("locale => axe.configure({ locale })", traducao_axe())
    opcoes = {"runOnly": {"type": "tag", "values": TAGS_WCAG}, "resultTypes": ["violations"]}
    return pagina.evaluate("opcoes => axe.run(document, opcoes)", opcoes)


def analisar_url(url: str) -> dict:
    """Abre a página no Chromium sem interface e roda o axe-core. Lança exceção em caso de falha.

    A página de demonstração é carregada a partir do template, sem nenhum acesso à rede: a demo funciona
    sem internet e dentro do worker do Docker.
    """
    from django.template.loader import render_to_string
    from playwright.sync_api import sync_playwright

    demo = e_pagina_demo(url)
    if not demo:
        validar_url_publica(url)
    tempo_limite = settings.VERIFICACAO_TEMPO_LIMITE * 1000
    with sync_playwright() as p:
        navegador = p.chromium.launch(headless=True)
        try:
            contexto = navegador.new_context(locale="pt-BR", viewport={"width": 1280, "height": 900})
            pagina = contexto.new_page()
            if demo:
                pagina.route("**/*", lambda rota: rota.abort("blockedbyclient"))
                pagina.set_content(render_to_string("demo/pagina_com_barreiras.html"), wait_until="load", timeout=tempo_limite)
            else:
                if not settings.VERIFICACAO_PERMITIR_REDE_LOCAL:
                    pagina.route("**/*", _bloquear_internos)
                pagina.goto(url, wait_until="load", timeout=tempo_limite)
            resposta = _rodar_axe(pagina)
        finally:
            navegador.close()
    return {
        "violacoes": [simplificar(v) for v in resposta.get("violations", [])],
        "versao_axe": (resposta.get("testEngine") or {}).get("version", ""),
    }


def executar(verificacao) -> None:
    """Executa uma VerificacaoAutomatica e grava o resultado (nunca lança exceção)."""
    verificacao.situacao = verificacao.EXECUTANDO
    verificacao.save(update_fields=["situacao"])
    try:
        resultado = analisar_url(verificacao.pagina.url)
    except UrlNaoPermitida as erro:
        verificacao.situacao, verificacao.erro = verificacao.FALHOU, str(erro)
    except Exception as erro:
        logger.warning("verificacao automatica falhou id=%s erro=%s", verificacao.pk, erro.__class__.__name__)
        verificacao.situacao = verificacao.FALHOU
        verificacao.erro = "Não foi possível abrir a página ou concluir a verificação (tempo esgotado, página fora do ar ou bloqueio)."
    else:
        verificacao.situacao = verificacao.CONCLUIDA
        verificacao.violacoes = resultado["violacoes"]
        verificacao.versao_axe = resultado["versao_axe"]
        verificacao.erro = ""
    verificacao.concluida_em = timezone.now()
    verificacao.save(update_fields=["situacao", "violacoes", "versao_axe", "erro", "concluida_em"])


def violacoes_do_criterio(verificacao, criterio) -> list[dict]:
    if verificacao is None or verificacao.situacao != verificacao.CONCLUIDA:
        return []
    codigos = criterio.codigos_wcag()
    return [v for v in verificacao.violacoes if codigos.intersection(v.get("wcag", []))]


def texto_da_sugestao(violacoes: list[dict]) -> tuple[str, str]:
    """(descrição, observação) para pré-preencher a avaliação — o auditor revisa antes de salvar."""
    descricao = " ".join(f"{v['ajuda']} ({v['n_elementos']} elemento{'s' if v['n_elementos'] != 1 else ''})." for v in violacoes)
    linhas = ["Detectado pela verificação automática (axe-core):"]
    for v in violacoes:
        linhas.append(f"- {v['regra']}: {v['ajuda']}")
        linhas.extend(f"  • {e['alvo']}" for e in v["elementos"][:5])
    return descricao, "\n".join(linhas)
