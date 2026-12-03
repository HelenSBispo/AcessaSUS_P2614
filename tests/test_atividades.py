"""Trilha de atividades: registro das ações, isolamento por órgão, filtros, CSV e retenção."""

import datetime

import pytest
from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone

from apps.atividades.models import ACOES, RegistroAtividade
from apps.atividades.registro import ip_cliente, registrar

from .conftest import SENHA


def _acoes():
    return list(RegistroAtividade.objects.values_list("acao", flat=True))


def test_login_logout_e_falha_sao_registrados(client, auditor):
    client.post(reverse("contas:entrar"), {"username": auditor.email, "password": "errada"})
    client.post(reverse("contas:entrar"), {"username": auditor.email, "password": SENHA})
    client.post(reverse("contas:sair"))
    assert sorted(_acoes()) == ["login", "login_falhou", "logout"]
    falha = RegistroAtividade.objects.get(acao="login_falhou")
    assert falha.usuario is None and falha.usuario_rotulo == auditor.email and falha.ip == "127.0.0.1"


def test_acoes_de_projeto_e_auditoria(cliente_auditor, auditor, base):
    cliente_auditor.post(reverse("projetos:novo"), {"nome": "P1", "esfera_orgao": "SMS", "url_base": "https://p1.gov.br"})
    from apps.projetos.models import Projeto

    p = Projeto.objects.get(nome="P1")
    cliente_auditor.post(reverse("projetos:detalhe", args=[p.pk]), {"nome_rota": "Inicial", "url": "https://p1.gov.br/"})
    cliente_auditor.post(reverse("auditorias:nova"), {"projeto": p.pk, "paginas": [p.paginas.get().pk], "base": base.pk})
    assert {"projeto_criado", "pagina_adicionada", "auditoria_iniciada"} <= set(_acoes())
    r = RegistroAtividade.objects.get(acao="projeto_criado")
    assert r.usuario == auditor and r.orgao == p.orgao and r.objeto_tipo == "Projeto" and r.objeto_id == p.pk


def test_aprovacao_de_cadastro_registrada(cliente_gestor, orgao):
    from apps.contas.perfis import AUDITOR
    from apps.contas.servicos import solicitar_cadastro

    c = solicitar_cadastro(email="n@exemplo.org", senha="Cadastro@Forte2026", nome="N", sobrenome="O", perfil=AUDITOR, orgao=orgao)
    cliente_gestor.post(reverse("contas:analisar_cadastro", args=[c.pk]), {"decisao": "aprovar", "perfil": AUDITOR})
    r = RegistroAtividade.objects.get(acao="cadastro_aprovado")
    assert "n@exemplo.org" in r.descricao and r.orgao == orgao


def test_gestor_ve_so_o_proprio_orgao(cliente_gestor, gestor, outro_orgao, orgao):
    registrar(None, "projeto_criado", "do meu órgão", usuario=gestor)
    registrar(None, "projeto_criado", "de outro órgão", orgao=outro_orgao, rotulo="x@y.org")
    corpo = cliente_gestor.get(reverse("atividades:lista")).content.decode()
    assert "do meu órgão" in corpo and "de outro órgão" not in corpo


def test_auditor_nao_ve_atividades(cliente_auditor):
    assert cliente_auditor.get(reverse("atividades:lista")).status_code == 403


def test_filtros(cliente_gestor, gestor, auditor):
    RegistroAtividade.objects.all().delete()  # descarta o login do force_login
    registrar(None, "login", usuario=auditor)
    registrar(None, "projeto_criado", "X", usuario=gestor)
    antigo = registrar(None, "projeto_removido", "Y", usuario=gestor)
    RegistroAtividade.objects.filter(pk=antigo.pk).update(momento=timezone.now() - datetime.timedelta(days=10))
    url = reverse("atividades:lista")
    assert cliente_gestor.get(url + "?acao=login").context["pagina"].paginator.count == 1
    assert cliente_gestor.get(url + f"?q={auditor.email}").context["pagina"].paginator.count == 1
    hoje = timezone.localdate().isoformat()
    assert cliente_gestor.get(url + f"?de={hoje}").context["pagina"].paginator.count == 2
    assert cliente_gestor.get(url + "?de=data-invalida").context["pagina"].paginator.count == 3


def test_csv_da_trilha(cliente_gestor, gestor):
    registrar(None, "projeto_criado", "=CMD()", usuario=gestor)
    r = cliente_gestor.get(reverse("atividades:lista") + "?formato=csv")
    texto = r.content.decode("utf-8")
    assert r["Content-Type"].startswith("text/csv") and texto.startswith("﻿") and "'=CMD()" in texto


def test_retencao(db, gestor):
    velho = registrar(None, "login", usuario=gestor)
    registrar(None, "login", usuario=gestor)
    RegistroAtividade.objects.filter(pk=velho.pk).update(momento=timezone.now() - datetime.timedelta(days=800))
    call_command("limpar_atividades")
    assert RegistroAtividade.objects.count() == 1


def test_registrar_nunca_lanca(db, monkeypatch):
    monkeypatch.setattr(RegistroAtividade.objects, "create", lambda **k: (_ for _ in ()).throw(RuntimeError()))
    assert registrar(None, "login") is None


@pytest.mark.parametrize(
    "meta, proxy, esperado",
    [
        ({"REMOTE_ADDR": "10.0.0.1"}, False, "10.0.0.1"),
        ({"REMOTE_ADDR": "10.0.0.1", "HTTP_X_FORWARDED_FOR": "200.1.1.1, 10.0.0.1"}, False, "10.0.0.1"),
        ({"REMOTE_ADDR": "10.0.0.1", "HTTP_X_FORWARDED_FOR": "200.1.1.1, 10.0.0.1"}, True, "200.1.1.1"),
        ({"REMOTE_ADDR": "lixo"}, False, None),
    ],
)
def test_ip_cliente(rf, settings, meta, proxy, esperado):
    settings.SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https") if proxy else None
    assert ip_cliente(rf.get("/", **meta)) == esperado


def test_todas_as_acoes_usadas_tem_rotulo():
    import pathlib
    import re

    raiz = pathlib.Path(__file__).resolve().parent.parent / "apps"
    usadas = set()
    for arquivo in raiz.rglob("*.py"):
        usadas |= set(re.findall(r'registrar\([^,]+,\s*"([a-z_0-9]+)"', arquivo.read_text(encoding="utf-8")))
    assert usadas and usadas <= set(ACOES), usadas - set(ACOES)
