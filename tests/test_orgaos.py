"""ADR-09 — isolamento entre órgãos e coautoria de auditorias."""

import importlib

import pytest
from django.core import mail
from django.urls import reverse

from apps.auditorias.models import ResultadoChecklist
from apps.contas.models import Cadastro, Orgao, PerfilUsuario
from apps.contas.perfis import AUDITOR, orgao_de
from apps.projetos.models import Projeto

from .conftest import SENHA

# ------------------------------------------------------------------ isolamento


def test_gestor_de_outro_orgao_nao_ve_auditoria(client, gestor_outro_orgao, auditoria):
    client.force_login(gestor_outro_orgao)
    assert client.get(reverse("auditorias:checklist", args=[auditoria.pk])).status_code == 403
    assert client.get(reverse("relatorios:consulta", args=[auditoria.pk])).status_code == 403
    assert auditoria.projeto.nome not in client.get(reverse("painel")).content.decode()


def test_auditor_de_outro_orgao_nao_ve_projeto(client, auditor_outro_orgao, projeto):
    client.force_login(auditor_outro_orgao)
    assert client.get(reverse("projetos:detalhe", args=[projeto.pk])).status_code == 404
    assert client.get(reverse("projetos:editar", args=[projeto.pk])).status_code == 404
    assert projeto.nome not in client.get(reverse("projetos:lista")).content.decode()
    r = client.post(reverse("projetos:remover", args=[projeto.pk]))
    assert r.status_code == 404 and Projeto.objects.filter(pk=projeto.pk).exists()


def test_nova_auditoria_so_lista_projetos_do_orgao(client, auditor_outro_orgao, projeto, base):
    client.force_login(auditor_outro_orgao)
    r = client.get(reverse("auditorias:nova") + f"?projeto={projeto.pk}")
    assert projeto.nome not in r.content.decode()
    r = client.post(reverse("auditorias:nova"), {"projeto": projeto.pk, "paginas": [projeto.paginas.first().pk], "base": base.pk})
    assert r.status_code == 400 and "projeto" in r.context["form"].errors


def test_gestor_ve_auditorias_do_proprio_orgao(cliente_gestor, auditoria):
    assert auditoria.projeto.nome in cliente_gestor.get(reverse("painel")).content.decode()
    assert cliente_gestor.get(reverse("relatorios:consulta", args=[auditoria.pk])).status_code == 200


def test_projeto_criado_fica_no_orgao_do_autor(cliente_auditor, auditor):
    r = cliente_auditor.post(
        reverse("projetos:novo"), {"nome": "Novo", "esfera_orgao": "SMS", "url_base": "https://novo.gov.br", "descricao": ""}
    )
    assert r.status_code == 302
    assert Projeto.objects.get(nome="Novo").orgao == orgao_de(auditor)


def test_auditor_nao_escolhe_orgao_do_projeto(cliente_auditor, outro_orgao, auditor):
    cliente_auditor.post(
        reverse("projetos:novo"),
        {"nome": "Tentativa", "esfera_orgao": "SMS", "url_base": "https://t.gov.br", "orgao": outro_orgao.pk},
    )
    assert Projeto.objects.get(nome="Tentativa").orgao == orgao_de(auditor)


def test_usuario_sem_orgao_nao_cria_projeto(client, django_user_model):
    from django.contrib.auth.models import Group

    u = django_user_model.objects.create_user(username="solto@exemplo.org", email="solto@exemplo.org", password=SENHA)
    u.groups.add(Group.objects.get(name=AUDITOR))
    client.force_login(u)
    r = client.post(reverse("projetos:novo"), {"nome": "X", "esfera_orgao": "SMS", "url_base": "https://x.gov.br"})
    assert r.status_code == 200 and "não está vinculada a um órgão" in r.content.decode()
    assert not Projeto.objects.filter(nome="X").exists()


# ------------------------------------------------------------------ gestão de usuários por órgão


def test_gestor_so_lista_usuarios_do_orgao(cliente_gestor, auditor, auditor_outro_orgao):
    corpo = cliente_gestor.get(reverse("contas:usuarios")).content.decode()
    assert auditor.email in corpo and auditor_outro_orgao.email not in corpo


def test_gestor_nao_altera_usuario_de_outro_orgao(cliente_gestor, auditor_outro_orgao):
    assert cliente_gestor.get(reverse("contas:alterar_usuario", args=[auditor_outro_orgao.pk])).status_code == 404
    assert cliente_gestor.post(reverse("contas:enviar_redefinicao", args=[auditor_outro_orgao.pk])).status_code == 404


def test_cadastro_vai_para_o_gestor_do_orgao_escolhido(client, gestor, gestor_outro_orgao, outro_orgao):
    dados = {
        "first_name": "Davi",
        "last_name": "Teles",
        "email": "davi@exemplo.org",
        "orgao": outro_orgao.pk,
        "perfil": AUDITOR,
        "password1": "Cadastro@Forte2026",
        "password2": "Cadastro@Forte2026",
        "aceite": "on",
    }
    assert client.post(reverse("contas:cadastro"), dados).status_code == 302
    cadastro = Cadastro.objects.get(usuario__username="davi@exemplo.org")
    assert cadastro.orgao == outro_orgao
    assert [m.to for m in mail.outbox] == [[gestor_outro_orgao.email]]


def test_gestor_nao_analisa_cadastro_de_outro_orgao(cliente_gestor, outro_orgao):
    from apps.contas.servicos import solicitar_cadastro

    c = solicitar_cadastro(email="x@exemplo.org", senha="Cadastro@Forte2026", nome="X", sobrenome="Y", perfil=AUDITOR, orgao=outro_orgao)
    r = cliente_gestor.post(reverse("contas:analisar_cadastro", args=[c.pk]), {"decisao": "aprovar", "perfil": AUDITOR})
    assert r.status_code == 404
    c.refresh_from_db()
    assert c.pendente


def test_aprovacao_mantem_o_orgao(cliente_gestor, orgao):
    from apps.contas.servicos import solicitar_cadastro

    c = solicitar_cadastro(email="y@exemplo.org", senha="Cadastro@Forte2026", nome="Y", sobrenome="Z", perfil=AUDITOR, orgao=orgao)
    cliente_gestor.post(reverse("contas:analisar_cadastro", args=[c.pk]), {"decisao": "aprovar", "perfil": AUDITOR})
    assert PerfilUsuario.objects.get(usuario=c.usuario).orgao == orgao


def test_orgao_inativo_nao_aparece_no_cadastro(client, outro_orgao):
    outro_orgao.ativo = False
    outro_orgao.save()
    assert outro_orgao.nome not in client.get(reverse("contas:cadastro")).content.decode()


# ------------------------------------------------------------------ administrador da plataforma


@pytest.fixture
def cliente_admin(client, django_user_model):
    admin = django_user_model.objects.create_superuser(username="admin@exemplo.org", email="admin@exemplo.org", password=SENHA)
    client.force_login(admin)
    return client


def test_administrador_gerencia_orgaos(cliente_admin):
    r = cliente_admin.post(reverse("contas:orgaos"), {"nome": "Secretaria Nova", "sigla": "SN", "ativo": "on"})
    assert r.status_code == 302
    o = Orgao.objects.get(nome="Secretaria Nova")
    cliente_admin.post(reverse("contas:orgaos"), {"id": o.pk, "nome": "Secretaria Renomeada", "sigla": "SR"})
    o.refresh_from_db()
    assert o.nome == "Secretaria Renomeada" and not o.ativo
    assert "Secretaria Renomeada" in cliente_admin.get(reverse("contas:orgaos")).content.decode()


def test_nome_de_orgao_duplicado_e_recusado(cliente_admin, orgao):
    r = cliente_admin.post(reverse("contas:orgaos"), {"nome": orgao.nome, "ativo": "on"})
    assert r.status_code == 400


def test_gestor_nao_gerencia_orgaos(cliente_gestor):
    assert cliente_gestor.get(reverse("contas:orgaos")).status_code == 403


def test_administrador_ve_todos_os_orgaos(cliente_admin, auditoria, auditor_outro_orgao):
    assert auditoria.projeto.nome in cliente_admin.get(reverse("painel")).content.decode()
    assert auditor_outro_orgao.email in cliente_admin.get(reverse("contas:usuarios")).content.decode()


def test_administrador_escolhe_orgao_do_projeto(cliente_admin, outro_orgao):
    r = cliente_admin.post(
        reverse("projetos:novo"), {"nome": "Do admin", "esfera_orgao": "SMS", "url_base": "https://a.gov.br", "orgao": outro_orgao.pk}
    )
    assert r.status_code == 302 and Projeto.objects.get(nome="Do admin").orgao == outro_orgao


# ------------------------------------------------------------------ migração de dados existentes


def test_migracao_vincula_dados_antigos_a_um_orgao_padrao(db, django_user_model, auditor):
    from django.apps import apps

    PerfilUsuario.objects.all().delete()
    django_user_model.objects.create_user(username="antigo@exemplo.org", password=SENHA)
    migracao = importlib.import_module("apps.projetos.migrations.0003_orgao_obrigatorio")
    migracao.vincular_ao_orgao_padrao(apps, None)
    padrao = Orgao.objects.get(nome=migracao.NOME_PADRAO)
    assert set(PerfilUsuario.objects.values_list("orgao", flat=True)) == {padrao.pk}


# ------------------------------------------------------------------ coautores


def test_responsavel_adiciona_coautor_que_passa_a_avaliar(cliente_auditor, auditoria, outro_auditor, client):
    r = cliente_auditor.post(reverse("auditorias:equipe", args=[auditoria.pk]), {"adicionar": outro_auditor.pk})
    assert r.status_code == 302 and auditoria.colaboradores.filter(pk=outro_auditor.pk).exists()

    from django.test import Client

    coautor = Client()
    coautor.force_login(outro_auditor)
    criterio, pagina = auditoria.base.criterios.first(), auditoria.paginas.first()
    assert auditoria.projeto.nome in coautor.get(reverse("painel")).content.decode()
    r = coautor.post(reverse("auditorias:avaliar", args=[auditoria.pk, criterio.pk, pagina.pk]), {"status": "CONFORME"})
    assert r.status_code == 302
    assert ResultadoChecklist.objects.get(auditoria=auditoria, criterio=criterio, pagina=pagina).registrado_por == outro_auditor


def test_coautor_nao_conclui_nem_gerencia_equipe(client, auditoria, outro_auditor):
    auditoria.colaboradores.add(outro_auditor)
    client.force_login(outro_auditor)
    assert client.post(reverse("auditorias:concluir", args=[auditoria.pk])).status_code == 403
    assert client.post(reverse("auditorias:equipe", args=[auditoria.pk]), {"remover": outro_auditor.pk}).status_code == 403


def test_auditor_sem_vinculo_nao_avalia(client, auditoria, outro_auditor):
    client.force_login(outro_auditor)
    criterio, pagina = auditoria.base.criterios.first(), auditoria.paginas.first()
    assert client.get(reverse("auditorias:avaliar", args=[auditoria.pk, criterio.pk, pagina.pk])).status_code == 403


def test_nao_adiciona_auditor_de_outro_orgao(cliente_auditor, auditoria, auditor_outro_orgao):
    r = cliente_auditor.post(reverse("auditorias:equipe", args=[auditoria.pk]), {"adicionar": auditor_outro_orgao.pk}, follow=True)
    assert not auditoria.colaboradores.exists() and "Escolha um auditor ativo" in r.content.decode()


def test_responsavel_remove_coautor(cliente_auditor, auditoria, outro_auditor):
    auditoria.colaboradores.add(outro_auditor)
    cliente_auditor.post(reverse("auditorias:equipe", args=[auditoria.pk]), {"remover": outro_auditor.pk})
    assert not auditoria.colaboradores.exists()


def test_tela_mostra_equipe_ao_responsavel(cliente_auditor, auditoria, outro_auditor):
    corpo = cliente_auditor.get(reverse("auditorias:checklist", args=[auditoria.pk])).content.decode()
    assert "Equipe da auditoria" in corpo and outro_auditor.get_full_name() in corpo
