"""Verificação em duas etapas (TOTP, RFC 6238) e cabeçalhos de segurança (CSP)."""

import re

import pytest
from django.urls import reverse

from apps.contas import dois_fatores
from apps.contas.models import DoisFatores, TentativaLogin

from .conftest import SENHA

SEGREDO_RFC = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"  # "12345678901234567890" em base32 (RFC 6238, apêndice B)


@pytest.mark.parametrize("momento, codigo", [(59, "287082"), (1111111109, "081804"), (1234567890, "005924"), (2000000000, "279037")])
def test_vetores_da_rfc_6238(momento, codigo):
    assert dois_fatores.codigo_totp(SEGREDO_RFC, dois_fatores.passo_atual(momento)) == codigo


def _codigo(segredo, delta=0):
    return dois_fatores.codigo_totp(segredo, dois_fatores.passo_atual() + delta)


def test_aceita_intervalos_vizinhos_e_recusa_reuso(auditor):
    segredo = dois_fatores.gerar_segredo()
    registro, codigos = dois_fatores.ativar(auditor, segredo, _codigo(segredo, -1))
    assert registro.ativo and len(codigos) == 10 and registro.codigos_restantes == 10
    assert not dois_fatores.verificar(registro, _codigo(segredo, -1))  # mesmo passo: reuso
    assert dois_fatores.verificar(registro, _codigo(segredo))
    assert not dois_fatores.verificar(registro, _codigo(segredo))
    assert not dois_fatores.verificar(registro, _codigo(segredo, 5))  # fora da janela


def test_codigo_de_recuperacao_uso_unico(auditor):
    segredo = dois_fatores.gerar_segredo()
    registro, codigos = dois_fatores.ativar(auditor, segredo, _codigo(segredo))
    assert dois_fatores.usar_codigo_recuperacao(registro, codigos[0].upper().replace("-", " "))
    assert not dois_fatores.usar_codigo_recuperacao(registro, codigos[0])
    assert registro.codigos_restantes == 9
    assert all(re.fullmatch(r"[a-z2-9]{4}-[a-z2-9]{4}", c) for c in codigos)
    assert codigos[1] not in str(registro.codigos_recuperacao)  # só hashes no banco


def test_uri_e_qr(auditor):
    uri = dois_fatores.uri_provisionamento("ABC", "a@b.org")
    assert uri.startswith("otpauth://totp/AcessaSUS%3Aa%40b.org?") and "issuer=AcessaSUS" in uri
    assert dois_fatores.qr_svg(uri).startswith("<svg")


# ------------------------------------------------------------------ fluxo nas telas


def _ativar_pela_tela(cliente, usuario):
    cliente.get(reverse("contas:configurar_2fa"))
    segredo = cliente.session["2fa_segredo"]
    r = cliente.post(reverse("contas:configurar_2fa"), {"acao": "ativar", "codigo": _codigo(segredo, -1)})
    assert r.status_code == 200 and "Guarde seus códigos" in r.content.decode()
    return segredo, r.context["codigos"]


def test_ativar_e_entrar_com_duas_etapas(client, cliente_auditor, auditor):
    segredo, _ = _ativar_pela_tela(cliente_auditor, auditor)
    client.logout()
    r = client.post(reverse("contas:entrar"), {"username": auditor.email, "password": SENHA})
    assert r.url == reverse("contas:verificar_2fa")
    assert client.get(reverse("painel")).status_code == 302  # ainda não entrou
    r = client.post(reverse("contas:verificar_2fa"), {"codigo": "000000"})
    assert r.status_code == 400
    r = client.post(reverse("contas:verificar_2fa"), {"codigo": _codigo(segredo)})
    assert r.status_code == 302 and client.get(reverse("painel")).status_code == 200


def test_codigo_errado_ao_ativar(cliente_auditor):
    cliente_auditor.get(reverse("contas:configurar_2fa"))
    r = cliente_auditor.post(reverse("contas:configurar_2fa"), {"acao": "ativar", "codigo": "123456"})
    assert r.status_code == 400 and not DoisFatores.objects.exists()


def test_entrar_com_codigo_de_recuperacao(client, cliente_auditor, auditor):
    _, codigos = _ativar_pela_tela(cliente_auditor, auditor)
    client.logout()
    client.post(reverse("contas:entrar"), {"username": auditor.email, "password": SENHA})
    r = client.post(reverse("contas:verificar_2fa"), {"codigo": codigos[3]}, follow=True)
    assert "Restam 9" in r.content.decode()


def test_bloqueio_apos_codigos_errados(client, cliente_auditor, auditor, settings):
    _ativar_pela_tela(cliente_auditor, auditor)
    client.logout()
    client.post(reverse("contas:entrar"), {"username": auditor.email, "password": SENHA})
    for _ in range(settings.LOGIN_MAX_TENTATIVAS):
        client.post(reverse("contas:verificar_2fa"), {"codigo": "111111"})
    r = client.post(reverse("contas:verificar_2fa"), {"codigo": "111111"}, follow=True)
    assert "Muitas tentativas" in r.content.decode()
    assert TentativaLogin.esta_bloqueado(f"2fa:{auditor.pk}")


def test_segundo_fator_expira(client, cliente_auditor, auditor):
    _ativar_pela_tela(cliente_auditor, auditor)
    client.logout()
    client.post(reverse("contas:entrar"), {"username": auditor.email, "password": SENHA})
    sessao = client.session
    sessao["2fa_pendente"]["inicio"] -= 3600
    sessao.save()
    r = client.post(reverse("contas:verificar_2fa"), {"codigo": "123456"}, follow=True)
    assert "tempo para digitar" in r.content.decode()


def test_verificar_sem_login_pendente(client, db):
    assert client.get(reverse("contas:verificar_2fa")).url == reverse("contas:entrar")


def test_desativar_quando_opcional(cliente_auditor, auditor):
    segredo, _ = _ativar_pela_tela(cliente_auditor, auditor)
    r = cliente_auditor.post(reverse("contas:configurar_2fa"), {"acao": "desativar", "codigo": _codigo(segredo)})
    assert r.url == reverse("contas:minha_conta") and not DoisFatores.objects.exists()


def test_novos_codigos_de_recuperacao(cliente_auditor, auditor):
    segredo, antigos = _ativar_pela_tela(cliente_auditor, auditor)
    r = cliente_auditor.post(reverse("contas:configurar_2fa"), {"acao": "novos_codigos", "codigo": _codigo(segredo)})
    novos = r.context["codigos"]
    assert set(novos).isdisjoint(antigos)
    assert not dois_fatores.usar_codigo_recuperacao(DoisFatores.objects.get(), antigos[0])


def test_obrigatoria_para_gestor(settings, cliente_gestor, gestor, auditor):
    from django.test import Client

    settings.DOIS_FATORES_GESTOR = "obrigatoria"
    r = cliente_gestor.get(reverse("contas:usuarios"))
    assert r.status_code == 302 and r.url.startswith(reverse("contas:configurar_2fa"))
    cliente_auditor = Client()
    cliente_auditor.force_login(auditor)
    assert cliente_auditor.get(reverse("projetos:lista")).status_code == 200  # auditor não é obrigado
    segredo, _ = _ativar_pela_tela(cliente_gestor, gestor)
    assert cliente_gestor.get(reverse("contas:usuarios")).status_code == 200
    r = cliente_gestor.post(reverse("contas:configurar_2fa"), {"acao": "desativar", "codigo": _codigo(segredo)}, follow=True)
    assert "é obrigatória" in r.content.decode() and DoisFatores.objects.filter(usuario=gestor).exists()


def test_gestor_redefine_dois_fatores_de_usuario(cliente_gestor, auditor):
    segredo = dois_fatores.gerar_segredo()
    dois_fatores.ativar(auditor, segredo, _codigo(segredo))
    assert "Remover verificação" in cliente_gestor.get(reverse("contas:alterar_usuario", args=[auditor.pk])).content.decode()
    cliente_gestor.post(reverse("contas:redefinir_2fa", args=[auditor.pk]))
    assert not DoisFatores.objects.filter(usuario=auditor).exists()


def test_gestor_nao_redefine_de_outro_orgao(cliente_gestor, auditor_outro_orgao):
    assert cliente_gestor.post(reverse("contas:redefinir_2fa", args=[auditor_outro_orgao.pk])).status_code == 404


def test_login_do_admin_passa_pela_tela_do_sistema(client, db):
    r = client.get("/admin/login/?next=/admin/")
    assert r.status_code == 302 and r.url.startswith(reverse("contas:entrar"))


# ------------------------------------------------------------------ cabeçalhos de segurança


def test_csp_com_nonce_no_script_da_pagina(client, db):
    r = client.get(reverse("contas:entrar"))
    csp = r["Content-Security-Policy"]
    nonce = re.search(r"'nonce-([^']+)'", csp).group(1)
    assert "default-src 'self'" in csp and "frame-ancestors 'none'" in csp and "object-src 'none'" in csp
    assert f'<script nonce="{nonce}">' in r.content.decode()
    assert "camera=()" in r["Permissions-Policy"]


def test_nonce_muda_a_cada_requisicao(client, db):
    a = client.get(reverse("contas:entrar"))["Content-Security-Policy"]
    b = client.get(reverse("contas:entrar"))["Content-Security-Policy"]
    assert a != b


def test_nenhum_script_inline_sem_nonce(cliente_auditor, auditoria):
    for url in [reverse("painel"), reverse("auditorias:checklist", args=[auditoria.pk]), reverse("contas:minha_conta")]:
        corpo = cliente_auditor.get(url).content.decode()
        for tag in re.findall(r"<script(?![^>]*\bsrc=)[^>]*>", corpo):
            assert "nonce=" in tag, (url, tag)
