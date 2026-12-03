"""Checklist v2.0 (WCAG 2.2 A/AA completo) e gestão de versões (rascunho → publicada)."""

import pytest
from django.core.exceptions import ValidationError
from django.urls import reverse

from apps.auditorias.forms import NovaAuditoriaForm
from apps.normas import servicos
from apps.normas.models import BaseNormativa, CriterioNormativo

# ------------------------------------------------------------------ conteúdo da v2.0

WCAG22_A_AA = {
    "1.1.1", "1.2.1", "1.2.2", "1.2.3", "1.2.4", "1.2.5", "1.3.1", "1.3.2", "1.3.3", "1.3.4", "1.3.5",
    "1.4.1", "1.4.2", "1.4.3", "1.4.4", "1.4.5", "1.4.10", "1.4.11", "1.4.12", "1.4.13",
    "2.1.1", "2.1.2", "2.1.4", "2.2.1", "2.2.2", "2.3.1", "2.4.1", "2.4.2", "2.4.3", "2.4.4", "2.4.5", "2.4.6", "2.4.7",
    "2.4.11", "2.5.1", "2.5.2", "2.5.3", "2.5.4", "2.5.7", "2.5.8",
    "3.1.1", "3.1.2", "3.2.1", "3.2.2", "3.2.3", "3.2.4", "3.2.6", "3.3.1", "3.3.2", "3.3.3", "3.3.4", "3.3.7", "3.3.8",
    "4.1.2", "4.1.3",
}  # fmt: skip


def test_v2_tem_todos_os_criterios_wcag22_a_e_aa(base):
    assert base.versao == "2.0" and base.vigente and base.publicada
    codigos = set(base.criterios.values_list("codigo", flat=True))
    assert codigos == WCAG22_A_AA and len(codigos) == 55
    assert "4.1.1" not in codigos  # removido na WCAG 2.2
    assert set(base.criterios.values_list("nivel_exigido", flat=True)) == {"A", "AA"}


def test_v2_por_principio(base):
    contagem = {p: base.criterios.filter(principio=p).count() for p, _ in CriterioNormativo.PRINCIPIOS}
    assert contagem == {"PERCEPTIVEL": 20, "OPERAVEL": 20, "COMPREENSIVEL": 13, "ROBUSTO": 2}


def test_todo_criterio_tem_orientacao_e_referencia(base):
    for c in base.criterios.all():
        assert c.titulo.endswith("?") and len(c.orientacao_verificacao) > 30
        assert c.codigos_wcag() == {c.codigo}


def test_v1_continua_publicada_mas_nao_vigente(db):
    v1 = BaseNormativa.objects.get(versao="1.0")
    assert v1.publicada and not v1.vigente and v1.criterios.count() == 8
    assert BaseNormativa.objects.filter(vigente=True).count() == 1


def test_ordem_natural_dos_codigos(base):
    codigos = list(base.criterios.filter(codigo__startswith="1.4.").values_list("codigo", flat=True))
    assert codigos == ["1.4.1", "1.4.2", "1.4.3", "1.4.4", "1.4.5", "1.4.10", "1.4.11", "1.4.12", "1.4.13"]


@pytest.mark.parametrize("codigo, ordem", [("1.4.10", 10410), ("2.5.8", 20508), ("C07", 7), ("X", 999999)])
def test_ordem_do_codigo(codigo, ordem):
    assert CriterioNormativo.ordem_do_codigo(codigo) == ordem


def test_codigos_wcag_das_referencias_da_v1(db):
    c07 = BaseNormativa.objects.get(versao="1.0").criterios.get(codigo="C07")
    assert c07.codigos_wcag() == {"1.3.1", "3.3.2"}


def test_checklist_da_auditoria_segue_a_ordem_natural(cliente_auditor, auditoria):
    corpo = cliente_auditor.get(reverse("auditorias:checklist", args=[auditoria.pk])).content.decode()
    assert corpo.index(">1.4.5<") < corpo.index(">1.4.10<")


# ------------------------------------------------------------------ serviço de versões


def _dados(**extra):
    d = {
        "codigo": "9.9.9",
        "titulo": "Novo critério?",
        "orientacao_verificacao": "Verifique algo importante.",
        "principio": "ROBUSTO",
        "referencias_normativas": "Equipe",
        "nivel_exigido": "AA",
    }
    d.update(extra)
    return servicos.DadosCriterio(**d)


@pytest.fixture
def rascunho(base):
    return servicos.criar_rascunho(base, nome="Checklist teste", versao="2.1")


def test_rascunho_copia_os_criterios_da_origem(rascunho, base):
    assert not rascunho.publicada and not rascunho.vigente and rascunho.origem == base
    assert set(rascunho.criterios.all()) == set(base.criterios.all())


def test_versao_repetida_e_recusada(base):
    with pytest.raises(ValidationError, match="Já existe"):
        servicos.criar_rascunho(base, nome="x", versao="2.0")


def test_alterar_criterio_compartilhado_copia_e_preserva_versao_publicada(rascunho, base):
    original = base.criterios.get(codigo="1.4.3")
    novo = servicos.alterar_criterio(rascunho, original, _dados(codigo="1.4.3", titulo="Contraste revisado?", principio="PERCEPTIVEL"))
    assert novo.pk != original.pk
    original.refresh_from_db()
    assert original.titulo != "Contraste revisado?" and base.criterios.filter(pk=original.pk).exists()
    assert rascunho.criterios.filter(pk=novo.pk).exists() and not rascunho.criterios.filter(pk=original.pk).exists()


def test_alterar_criterio_exclusivo_do_rascunho_atualiza_no_lugar(rascunho):
    c = servicos.incluir_criterio(rascunho, _dados())
    alterado = servicos.alterar_criterio(rascunho, c, _dados(titulo="Outro?"))
    assert alterado.pk == c.pk and alterado.titulo == "Outro?"


def test_codigo_duplicado_na_mesma_versao_e_recusado(rascunho):
    with pytest.raises(ValidationError, match="já tem um critério"):
        servicos.incluir_criterio(rascunho, _dados(codigo="1.1.1"))


def test_versao_publicada_e_imutavel(base):
    with pytest.raises(ValidationError, match="não podem ser alteradas"):
        servicos.incluir_criterio(base, _dados())
    with pytest.raises(ValidationError):
        servicos.remover_criterio(base, base.criterios.first())


def test_remover_criterio_do_rascunho_preserva_o_compartilhado(rascunho, base):
    c = base.criterios.get(codigo="1.1.1")
    servicos.remover_criterio(rascunho, c)
    assert CriterioNormativo.objects.filter(pk=c.pk).exists() and not rascunho.criterios.filter(pk=c.pk).exists()
    proprio = servicos.incluir_criterio(rascunho, _dados())
    servicos.remover_criterio(rascunho, proprio)
    assert not CriterioNormativo.objects.filter(pk=proprio.pk).exists()


def test_publicar_torna_vigente_e_unica(rascunho, base):
    servicos.publicar(rascunho)
    base.refresh_from_db()
    assert rascunho.publicada and rascunho.vigente and not base.vigente
    servicos.definir_vigente(base)
    rascunho.refresh_from_db()
    assert not rascunho.vigente and BaseNormativa.objects.filter(vigente=True).get() == base


def test_publicar_sem_criterios_e_recusado(db):
    vazio = servicos.criar_rascunho(None, nome="Vazio", versao="0.1")
    with pytest.raises(ValidationError, match="ao menos um critério"):
        servicos.publicar(vazio)


def test_rascunho_nao_pode_ser_vigente(rascunho):
    with pytest.raises(ValidationError):
        servicos.definir_vigente(rascunho)


def test_excluir_rascunho_remove_apenas_criterios_proprios(rascunho, base):
    proprio = servicos.incluir_criterio(rascunho, _dados())
    servicos.excluir_rascunho(rascunho)
    assert not CriterioNormativo.objects.filter(pk=proprio.pk).exists()
    assert base.criterios.count() == 55


def test_rascunho_nao_aparece_ao_iniciar_auditoria(rascunho, auditor):
    form = NovaAuditoriaForm(usuario=auditor)
    assert rascunho not in form.fields["base"].queryset


# ------------------------------------------------------------------ telas


def test_auditor_consulta_mas_nao_gerencia(cliente_auditor, base):
    assert cliente_auditor.get(reverse("normas:versoes")).status_code == 200
    corpo = cliente_auditor.get(reverse("normas:versao", args=[base.pk])).content.decode()
    assert "Criar nova versão" not in corpo
    r = cliente_auditor.post(reverse("normas:nova_versao", args=[base.pk]), {"nome": "x", "versao": "9"})
    assert r.status_code == 403


def test_gestor_cria_edita_e_publica_versao(cliente_gestor, base):
    r = cliente_gestor.post(reverse("normas:nova_versao", args=[base.pk]), {"nome": "Checklist 2.1", "versao": "2.1"})
    rascunho = BaseNormativa.objects.get(versao="2.1")
    assert r.url == reverse("normas:versao", args=[rascunho.pk])

    assert cliente_gestor.get(reverse("normas:incluir_criterio", args=[rascunho.pk])).status_code == 200
    r = cliente_gestor.post(
        reverse("normas:incluir_criterio", args=[rascunho.pk]),
        {
            "codigo": "C99",
            "titulo": "Há atendimento em Libras?",
            "orientacao_verificacao": "Procure o acesso ao atendimento em Libras.",
            "principio": "PERCEPTIVEL",
            "referencias_normativas": "Lei 13.146/2015",
            "nivel_exigido": "AA",
        },
    )
    assert r.status_code == 302 and rascunho.criterios.filter(codigo="C99").exists()

    c = rascunho.criterios.get(codigo="1.1.1")
    r = cliente_gestor.post(reverse("normas:remover_criterio", args=[rascunho.pk, c.pk]))
    assert not rascunho.criterios.filter(codigo="1.1.1").exists()

    cliente_gestor.post(reverse("normas:acao_versao", args=[rascunho.pk, "publicar"]), {"vigente": "1"})
    rascunho.refresh_from_db()
    assert rascunho.publicada and rascunho.vigente and rascunho.criterios.count() == 55


def test_tela_de_criterio_valida_codigo_repetido(cliente_gestor, rascunho):
    r = cliente_gestor.post(
        reverse("normas:incluir_criterio", args=[rascunho.pk]),
        {
            "codigo": "1.1.1",
            "titulo": "x?",
            "orientacao_verificacao": "y",
            "principio": "ROBUSTO",
            "referencias_normativas": "z",
            "nivel_exigido": "A",
        },
    )
    assert r.status_code == 400 and "já tem um critério" in r.content.decode()


def test_versao_publicada_nao_abre_edicao(cliente_gestor, base):
    r = cliente_gestor.get(reverse("normas:incluir_criterio", args=[base.pk]), follow=True)
    assert "não podem ser alteradas" in r.content.decode()


def test_gestor_exclui_rascunho(cliente_gestor, rascunho):
    r = cliente_gestor.post(reverse("normas:acao_versao", args=[rascunho.pk, "excluir"]))
    assert r.url == reverse("normas:versoes") and not BaseNormativa.objects.filter(pk=rascunho.pk).exists()


def test_acao_desconhecida(cliente_gestor, base):
    r = cliente_gestor.post(reverse("normas:acao_versao", args=[base.pk, "explodir"]), follow=True)
    assert "Ação desconhecida" in r.content.decode()
