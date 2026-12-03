"""UC-01 completo (manter projetos e páginas), paginação (DT-08) e RN04 reforçada (RA-04)."""

import pytest
from django.core.exceptions import ValidationError
from django.urls import reverse

from apps.contas.perfis import orgao_de
from apps.projetos.models import Pagina, Projeto
from apps.projetos.validacao import validar_url_sem_dado_pessoal


@pytest.mark.parametrize(
    "url",
    [
        "https://exemplo.gov.br/consulta?id=12345678901",
        "https://exemplo.gov.br/paciente/123.456.789-09",
        "https://exemplo.gov.br/?c=700000000000005",
        "https://exemplo.gov.br/?contato=maria@exemplo.com",
    ],
    ids=["cpf-em-parametro-qualquer", "cpf-no-caminho", "cns", "email"],
)
def test_url_com_valor_pessoal_e_recusada(url):
    with pytest.raises(ValidationError):
        validar_url_sem_dado_pessoal(url)


@pytest.mark.parametrize("url", ["https://exemplo.gov.br/exames/2026/agendar?pagina=2", "https://exemplo.gov.br/unidade/4321"])
def test_url_sem_dado_pessoal_e_aceita(url):
    validar_url_sem_dado_pessoal(url)


def test_editar_projeto(cliente_auditor, projeto):
    r = cliente_auditor.post(
        reverse("projetos:editar", args=[projeto.pk]),
        {"nome": "Portal renomeado", "esfera_orgao": projeto.esfera_orgao, "url_base": projeto.url_base, "descricao": ""},
    )
    assert r.status_code == 302
    projeto.refresh_from_db()
    assert projeto.nome == "Portal renomeado"


def test_editar_pagina_fora_de_auditoria(cliente_auditor, projeto):
    pg = projeto.paginas.first()
    r = cliente_auditor.post(
        reverse("projetos:editar_pagina", args=[projeto.pk, pg.pk]), {"nome_rota": "Início", "url": "https://exemplo.gov.br/inicio"}
    )
    assert r.status_code == 302
    pg.refresh_from_db()
    assert (pg.nome_rota, pg.url) == ("Início", "https://exemplo.gov.br/inicio")


def test_url_de_pagina_em_auditoria_nao_muda(cliente_auditor, auditoria):
    pg = auditoria.paginas.first()
    url_original = pg.url
    r = cliente_auditor.post(
        reverse("projetos:editar_pagina", args=[pg.projeto_id, pg.pk]), {"nome_rota": "Outro nome", "url": "https://exemplo.gov.br/x"}
    )
    assert r.status_code == 400
    pg.refresh_from_db()
    assert pg.url == url_original


def test_editar_pagina_para_url_duplicada_e_recusado(cliente_auditor, projeto):
    a, b = projeto.paginas.all()
    r = cliente_auditor.post(reverse("projetos:editar_pagina", args=[projeto.pk, b.pk]), {"nome_rota": b.nome_rota, "url": a.url})
    assert r.status_code == 400


def test_remover_pagina_livre_e_bloquear_pagina_auditada(cliente_auditor, auditoria):
    projeto = auditoria.projeto
    livre = projeto.adicionar_pagina("Sem auditoria", "https://exemplo.gov.br/livre")
    cliente_auditor.post(reverse("projetos:remover_pagina", args=[projeto.pk, livre.pk]))
    assert not Pagina.objects.filter(pk=livre.pk).exists()
    usada = auditoria.paginas.first()
    cliente_auditor.post(reverse("projetos:remover_pagina", args=[projeto.pk, usada.pk]))
    assert Pagina.objects.filter(pk=usada.pk).exists()


def test_remover_projeto_so_sem_auditorias(cliente_auditor, auditoria, auditor):
    cliente_auditor.post(reverse("projetos:remover", args=[auditoria.projeto_id]))
    assert Projeto.objects.filter(pk=auditoria.projeto_id).exists()
    vazio = Projeto.objects.create(nome="Vazio", esfera_orgao="X", url_base="https://v.gov.br", criado_por=auditor, orgao=orgao_de(auditor))
    cliente_auditor.post(reverse("projetos:remover", args=[vazio.pk]))
    assert not Projeto.objects.filter(pk=vazio.pk).exists()


def test_gestor_nao_edita_nem_remove(cliente_gestor, projeto):
    assert cliente_gestor.get(reverse("projetos:editar", args=[projeto.pk])).status_code == 403
    assert cliente_gestor.post(reverse("projetos:remover", args=[projeto.pk])).status_code == 403
    pg = projeto.paginas.first()
    assert cliente_gestor.post(reverse("projetos:remover_pagina", args=[projeto.pk, pg.pk])).status_code == 403


def test_lista_paginada_e_com_busca(cliente_auditor, auditor):
    for i in range(12):
        Projeto.objects.create(
            nome=f"Projeto {i:02d}", esfera_orgao="SMS", url_base=f"https://p{i}.gov.br", criado_por=auditor, orgao=orgao_de(auditor)
        )
    r = cliente_auditor.get(reverse("projetos:lista"))
    assert len(r.context["projetos"]) == 10 and r.context["page_obj"].paginator.num_pages == 2
    r = cliente_auditor.get(reverse("projetos:lista"), {"q": "Projeto 11"})
    assert [p.nome for p in r.context["projetos"]] == ["Projeto 11"]


def test_painel_filtra_por_situacao(cliente_auditor, auditoria):
    r = cliente_auditor.get(reverse("painel"), {"situacao": "CONCLUIDA"})
    assert r.context["pagina"].paginator.count == 0
    r = cliente_auditor.get(reverse("painel"), {"situacao": "EM_ANDAMENTO"})
    assert r.context["pagina"].paginator.count == 1
