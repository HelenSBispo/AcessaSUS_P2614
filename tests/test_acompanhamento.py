"""Plano de correção, reauditoria, comparação, evolução e exportação em planilha."""

import csv
import datetime
import io

import pytest
from django.core.exceptions import ValidationError
from django.urls import reverse
from django.utils import timezone

from apps.auditorias import acompanhamento
from apps.auditorias.models import Auditoria, NaoConformidade, ResultadoChecklist
from apps.auditorias.servicos import DadosAvaliacao, concluir_auditoria, registrar_avaliacao
from apps.normas.models import BaseNormativa


def _nc(descricao="Falha", impacto="ALTO", alcance="GLOBAL"):
    return DadosAvaliacao(
        status=ResultadoChecklist.NAO_CONFORME,
        descricao=descricao,
        impacto=impacto,
        alcance=alcance,
        evidencias=[("OBSERVACAO_TEXTUAL", "Observado no teste.", None)],
    )


def _preencher(auditoria, usuario, falhas: set[str]):
    """Registra todos os critérios; os códigos em `falhas` ficam Não Conformes na primeira página."""
    primeira = auditoria.paginas.order_by("pk").first()
    for pagina in auditoria.paginas.all():
        for criterio in auditoria.base.criterios.all():
            dados = (
                _nc(f"{criterio.codigo} falhou")
                if (criterio.codigo in falhas and pagina == primeira)
                else DadosAvaliacao(status="CONFORME")
            )
            registrar_avaliacao(auditoria, criterio, pagina, usuario, dados)
    assert concluir_auditoria(auditoria) == []
    return auditoria


@pytest.fixture
def concluida(auditoria, auditor):
    return _preencher(auditoria, auditor, {"1.1.1", "1.4.3", "2.1.1"})


def _nc_de(auditoria, codigo):
    return NaoConformidade.objects.get(resultado__auditoria=auditoria, resultado__criterio__codigo=codigo)


# ------------------------------------------------------------------ plano de correção


def test_nc_nasce_aberta(concluida):
    assert set(NaoConformidade.objects.values_list("situacao_correcao", flat=True)) == {NaoConformidade.ABERTA}


def test_atualizar_correcao(concluida, gestor):
    nc = _nc_de(concluida, "1.1.1")
    acompanhamento.atualizar_correcao(nc, gestor, situacao="EM_CORRECAO", responsavel="Fornecedor", prazo=datetime.date(2030, 1, 1))
    nc.refresh_from_db()
    assert nc.situacao_correcao == "EM_CORRECAO" and nc.responsavel_correcao == "Fornecedor"
    assert nc.correcao_atualizada_por == gestor and nc.correcao_atualizada_em
    assert not nc.atrasada


def test_prazo_vencido_e_atrasado(concluida, gestor):
    nc = _nc_de(concluida, "1.1.1")
    ontem = timezone.localdate() - datetime.timedelta(days=1)
    acompanhamento.atualizar_correcao(nc, gestor, situacao="ABERTA", prazo=ontem)
    assert nc.atrasada
    acompanhamento.atualizar_correcao(nc, gestor, situacao="CORRIGIDA", prazo=ontem)
    assert not nc.atrasada  # corrigida não fica atrasada


def test_nao_sera_corrigida_exige_justificativa(concluida, gestor):
    with pytest.raises(ValidationError, match="não será corrigida"):
        acompanhamento.atualizar_correcao(_nc_de(concluida, "1.1.1"), gestor, situacao="NAO_SERA_CORRIGIDA")


def test_plano_so_depois_da_conclusao(auditoria, auditor):
    registrar_avaliacao(auditoria, auditoria.base.criterios.first(), auditoria.paginas.first(), auditor, _nc())
    nc = NaoConformidade.objects.get()
    with pytest.raises(ValidationError, match="concluída"):
        acompanhamento.atualizar_correcao(nc, auditor, situacao="CORRIGIDA")


def test_resumo_de_correcoes(concluida, gestor):
    acompanhamento.atualizar_correcao(_nc_de(concluida, "1.1.1"), gestor, situacao="CORRIGIDA")
    resumo = acompanhamento.resumo_correcoes(NaoConformidade.objects.all())
    assert resumo["total"] == 3 and resumo["por_situacao"]["CORRIGIDA"] == 1 and resumo["percentual_corrigido"] == 33


def test_tela_do_plano_e_atualizacao(cliente_gestor, concluida):
    corpo = cliente_gestor.get(reverse("auditorias:correcoes", args=[concluida.pk])).content.decode()
    assert "Plano de correção" in corpo and "1.4.3" in corpo
    nc = _nc_de(concluida, "1.4.3")
    assert cliente_gestor.get(reverse("auditorias:correcao", args=[nc.pk])).status_code == 200
    r = cliente_gestor.post(
        reverse("auditorias:correcao", args=[nc.pk]), {"situacao": "EM_CORRECAO", "responsavel": "Equipe web", "prazo": "2030-05-10"}
    )
    assert r.status_code == 302
    nc.refresh_from_db()
    assert nc.situacao_correcao == "EM_CORRECAO" and nc.prazo_correcao == datetime.date(2030, 5, 10)


def test_tela_recusa_nao_sera_corrigida_sem_observacao(cliente_gestor, concluida):
    nc = _nc_de(concluida, "1.4.3")
    r = cliente_gestor.post(reverse("auditorias:correcao", args=[nc.pk]), {"situacao": "NAO_SERA_CORRIGIDA"})
    assert r.status_code == 400


def test_filtro_de_atrasadas(cliente_gestor, concluida, gestor):
    nc = _nc_de(concluida, "2.1.1")
    acompanhamento.atualizar_correcao(nc, gestor, situacao="ABERTA", prazo=datetime.date(2020, 1, 1))
    corpo = cliente_gestor.get(reverse("auditorias:correcoes", args=[concluida.pk]) + "?situacao=ATRASADA").content.decode()
    assert "1 não conformidade com o filtro atual" in corpo
    assert "correção com prazo vencido" in cliente_gestor.get(reverse("painel")).content.decode()


def test_outro_orgao_nao_ve_nem_altera_plano(client, gestor_outro_orgao, concluida):
    client.force_login(gestor_outro_orgao)
    nc = _nc_de(concluida, "1.1.1")
    assert client.get(reverse("auditorias:correcoes", args=[concluida.pk])).status_code == 403
    assert client.post(reverse("auditorias:correcao", args=[nc.pk]), {"situacao": "CORRIGIDA"}).status_code == 403


def test_relatorio_gerado_nao_muda_com_o_plano(concluida, gestor):
    from apps.relatorios.geracao import gerar_html

    antes = gerar_html(concluida)
    acompanhamento.atualizar_correcao(_nc_de(concluida, "1.1.1"), gestor, situacao="CORRIGIDA")
    assert "Corrigida" not in gerar_html(concluida).replace(antes, "")


# ------------------------------------------------------------------ reauditoria e comparação


def test_reauditoria_copia_paginas_e_usa_checklist_vigente(concluida, auditor):
    nova = acompanhamento.iniciar_reauditoria(concluida, auditor)
    assert nova.origem == concluida and set(nova.paginas.all()) == set(concluida.paginas.all())
    assert nova.base == BaseNormativa.objects.get(vigente=True) and nova.status == Auditoria.EM_ANDAMENTO


def test_nao_reaudita_auditoria_em_andamento(auditoria, auditor):
    with pytest.raises(ValidationError):
        acompanhamento.iniciar_reauditoria(auditoria, auditor)


def test_comparacao_e_aplicacao_no_plano(concluida, auditor, gestor):
    acompanhamento.atualizar_correcao(_nc_de(concluida, "2.1.1"), gestor, situacao="CORRIGIDA")  # diz corrigida, mas não foi
    nova = acompanhamento.iniciar_reauditoria(concluida, auditor)
    _preencher(nova, auditor, {"2.1.1", "3.3.1"})  # 1.1.1 e 1.4.3 corrigidas; 2.1.1 persiste; 3.3.1 nova
    c = acompanhamento.comparar(concluida, nova)
    assert {i.criterio.codigo for i in c.corrigidas} == {"1.1.1", "1.4.3"}
    assert {i.criterio.codigo for i in c.persistentes} == {"2.1.1"}
    assert {i.criterio.codigo for i in c.novas} == {"3.3.1"}

    efeito = acompanhamento.aplicar_reauditoria(nova, auditor)
    assert efeito == {"corrigidas": 2, "reabertas": 1}
    assert _nc_de(concluida, "1.1.1").situacao_correcao == "CORRIGIDA"
    assert "reauditoria" in _nc_de(concluida, "1.1.1").observacao_correcao
    reaberta = _nc_de(concluida, "2.1.1")
    assert reaberta.situacao_correcao == "ABERTA" and "Reaberta" in reaberta.observacao_correcao


def test_comparacao_entre_versoes_usa_o_criterio_wcag(projeto, auditor):
    """C04 da v1.0 cita WCAG 1.1.1 e deve parear com o 1.1.1 da v2.0."""
    from apps.auditorias.servicos import iniciar_auditoria

    v1 = BaseNormativa.objects.get(versao="1.0")
    antiga = _preencher(iniciar_auditoria(projeto, projeto.paginas.all(), v1, auditor), auditor, {"C04"})
    nova = _preencher(acompanhamento.iniciar_reauditoria(antiga, auditor), auditor, set())
    c = acompanhamento.comparar(antiga, nova)
    assert [i.criterio.codigo for i in c.corrigidas] == ["C04"] and not c.novas


def test_fluxo_de_reauditoria_pelas_telas(cliente_auditor, concluida, auditor):
    r = cliente_auditor.post(reverse("auditorias:reauditar", args=[concluida.pk]))
    nova = Auditoria.objects.get(origem=concluida)
    assert r.url == reverse("auditorias:checklist", args=[nova.pk])
    for pagina in nova.paginas.all():
        for criterio in nova.base.criterios.all():
            registrar_avaliacao(nova, criterio, pagina, auditor, DadosAvaliacao(status="CONFORME"))
    r = cliente_auditor.post(reverse("auditorias:concluir", args=[nova.pk]), follow=True)
    assert "3 correções confirmadas" in r.content.decode()
    corpo = cliente_auditor.get(reverse("auditorias:comparacao", args=[nova.pk])).content.decode()
    assert "Corrigidas (3)" in corpo and "Persistentes (0)" in corpo


def test_comparacao_sem_origem_redireciona(cliente_auditor, concluida):
    r = cliente_auditor.get(reverse("auditorias:comparacao", args=[concluida.pk]), follow=True)
    assert "não é uma reauditoria" in r.content.decode()


def test_gestor_nao_reaudita(cliente_gestor, concluida):
    assert cliente_gestor.post(reverse("auditorias:reauditar", args=[concluida.pk])).status_code == 403


def test_consulta_mostra_acoes_de_acompanhamento(cliente_auditor, concluida):
    corpo = cliente_auditor.get(reverse("relatorios:consulta", args=[concluida.pk])).content.decode()
    assert "Plano de correção" in corpo and "Reauditar" in corpo and "Planilha (Excel)" in corpo


# ------------------------------------------------------------------ evolução


def test_evolucao_do_projeto(cliente_gestor, concluida, auditor):
    nova = _preencher(acompanhamento.iniciar_reauditoria(concluida, auditor), auditor, {"2.1.1"})
    pontos = acompanhamento.evolucao([nova, concluida])
    assert [p.auditoria for p in pontos] == [concluida, nova]
    assert [p.total_ncs for p in pontos] == [3, 1]
    assert pontos[0].por_principio["PERCEPTIVEL"] == 2 and pontos[1].por_principio["OPERAVEL"] == 1
    assert pontos[1].percentual_conformidade == round(100 * 109 / 110)
    corpo = cliente_gestor.get(reverse("projetos:evolucao", args=[concluida.projeto_id])).content.decode()
    assert f"#{concluida.pk}" in corpo and f"reauditoria de #{concluida.pk}" in corpo


def test_evolucao_sem_auditorias(cliente_auditor, projeto):
    assert "Nenhuma auditoria concluída" in cliente_auditor.get(reverse("projetos:evolucao", args=[projeto.pk])).content.decode()


# ------------------------------------------------------------------ planilhas


def test_csv_com_bom_ponto_e_virgula_e_plano(cliente_gestor, concluida, gestor):
    acompanhamento.atualizar_correcao(_nc_de(concluida, "1.1.1"), gestor, situacao="EM_CORRECAO", responsavel="=HYPERLINK(1)")
    r = cliente_gestor.get(reverse("relatorios:planilha", args=[concluida.pk, "csv"]))
    assert r.status_code == 200 and r["Content-Type"].startswith("text/csv")
    texto = r.content.decode("utf-8")
    assert texto.startswith("﻿")
    linhas = list(csv.reader(io.StringIO(texto.lstrip("﻿")), delimiter=";"))
    assert linhas[0][0] == "Severidade" and len(linhas) == 4
    assert linhas[1][0] == "Alta"  # ordenado por severidade
    assert "'=HYPERLINK(1)" in texto  # fórmula neutralizada


def test_xlsx_abre_com_as_abas(cliente_gestor, concluida):
    from openpyxl import load_workbook

    r = cliente_gestor.get(reverse("relatorios:planilha", args=[concluida.pk, "xlsx"]))
    assert r.status_code == 200
    livro = load_workbook(io.BytesIO(r.content))
    assert livro.sheetnames == ["Não conformidades", "Resumo"]
    aba = livro["Não conformidades"]
    assert aba.max_row == 4 and aba["C1"].value == "Critério"


def test_planilha_so_de_auditoria_concluida(cliente_auditor, auditoria):
    r = cliente_auditor.get(reverse("relatorios:planilha", args=[auditoria.pk, "csv"]), follow=True)
    assert "só pode ser baixada" in r.content.decode()


def test_formato_de_planilha_invalido(cliente_auditor, concluida):
    assert cliente_auditor.get(reverse("relatorios:planilha", args=[concluida.pk, "ods"])).status_code == 403


def test_seed_demo_com_reauditoria(db):
    from django.core.management import call_command

    call_command("seed_demo", reauditoria=True, verbosity=0)
    call_command("seed_demo", reauditoria=True, verbosity=0)  # idempotente
    nova = Auditoria.objects.get(origem__isnull=False)
    assert nova.concluida and Auditoria.objects.filter(origem__isnull=False).count() == 1
    c = acompanhamento.comparar(nova.origem, nova)
    assert {i.criterio.codigo for i in c.corrigidas} == {"1.1.1", "2.4.4"}
    assert {i.criterio.codigo for i in c.persistentes} == {"2.1.1", "1.4.3"}
    assert _nc_de(nova.origem, "1.1.1").situacao_correcao == "CORRIGIDA"


def test_evolucao_mostra_taxa_de_correcao(cliente_gestor, concluida, auditor, gestor):
    acompanhamento.atualizar_correcao(_nc_de(concluida, "1.4.3"), gestor, situacao="EM_CORRECAO", prazo=datetime.date(2020, 1, 1))
    nova = _preencher(acompanhamento.iniciar_reauditoria(concluida, auditor), auditor, {"2.1.1"})
    acompanhamento.aplicar_reauditoria(nova, auditor)  # confirma 1.1.1 e 1.4.3
    pontos = acompanhamento.evolucao([concluida, nova])
    assert pontos[0].correcao["percentual_corrigido"] == 67  # 2 de 3
    assert pontos[0].correcao["por_situacao"]["ABERTA"] == 1 and pontos[0].correcao["atrasadas"] == 0
    assert pontos[1].correcao["total"] == 1 and pontos[1].correcao["percentual_corrigido"] == 0

    r = cliente_gestor.get(reverse("projetos:evolucao", args=[concluida.projeto_id]))
    assert r.context["correcao_total"] == {"total": 4, "corrigidas": 2, "atrasadas": 0, "percentual": 50}
    corpo = r.content.decode()
    assert "Andamento das correções" in corpo and "taxa de correção (2 de 4" in corpo and "67%" in corpo


def test_evolucao_conta_prazo_vencido(cliente_gestor, concluida, gestor):
    acompanhamento.atualizar_correcao(_nc_de(concluida, "2.1.1"), gestor, situacao="ABERTA", prazo=datetime.date(2020, 1, 1))
    r = cliente_gestor.get(reverse("projetos:evolucao", args=[concluida.projeto_id]))
    assert r.context["correcao_total"]["atrasadas"] == 1 and "selo-atrasada" in r.content.decode()
