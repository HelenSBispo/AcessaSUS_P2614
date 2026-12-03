"""Testes de integridade e validações de escopo dos serviços de auditoria (UC-02, UC-03)."""

from datetime import date

import pytest
from django.core.exceptions import ValidationError

from apps.auditorias.servicos import DadosAvaliacao, iniciar_auditoria, registrar_avaliacao
from apps.contas.perfis import orgao_de
from apps.normas.models import BaseNormativa, CriterioNormativo
from apps.projetos.models import Pagina, Projeto


def _criar_criterio(codigo: str = "C90") -> CriterioNormativo:
    return CriterioNormativo.objects.create(
        codigo=codigo,
        titulo="Critério de teste",
        orientacao_verificacao="Verificar elemento.",
        principio="PERCEPTIVEL",
        referencias_normativas="eMAG 1.1; WCAG 1.1.1",
        nivel_exigido="A",
    )


def _criar_base(nome: str = "Base Teste", versao: str = "1.0", criterios=None) -> BaseNormativa:
    base = BaseNormativa.objects.create(nome=nome, versao=versao, data_publicacao=date(2026, 11, 29))
    if criterios:
        base.criterios.set(criterios)
    return base


def _criar_projeto(auditor, nome: str = "Portal Teste", url_base: str = "https://exemplo.gov.br") -> Projeto:
    return Projeto.objects.create(
        nome=nome,
        esfera_orgao="Secretaria Municipal de Saúde",
        url_base=url_base,
        criado_por=auditor,
        orgao=orgao_de(auditor),
    )


@pytest.mark.django_db
def test_iniciar_auditoria_rejeita_sem_paginas(auditor):
    projeto = _criar_projeto(auditor)
    criterio = _criar_criterio("C91")
    base = _criar_base(criterios=[criterio])

    with pytest.raises(ValidationError, match="Selecione ao menos uma página"):
        iniciar_auditoria(projeto, [], base, auditor)


@pytest.mark.django_db
def test_iniciar_auditoria_rejeita_pagina_de_outro_projeto(auditor):
    projeto_a = _criar_projeto(auditor, nome="Projeto A", url_base="https://a.gov.br")
    projeto_b = _criar_projeto(auditor, nome="Projeto B", url_base="https://b.gov.br")
    pagina_b = Pagina.objects.create(projeto=projeto_b, nome_rota="Home B", url="https://b.gov.br/")
    criterio = _criar_criterio("C92")
    base = _criar_base(criterios=[criterio])

    with pytest.raises(ValidationError, match="pertencer ao projeto selecionado"):
        iniciar_auditoria(projeto_a, [pagina_b], base, auditor)


@pytest.mark.django_db
def test_iniciar_auditoria_rejeita_base_sem_criterios(auditor):
    projeto = _criar_projeto(auditor)
    pagina = Pagina.objects.create(projeto=projeto, nome_rota="Home", url="https://exemplo.gov.br/")
    base_vazia = _criar_base(nome="Base Vazia")

    with pytest.raises(ValidationError, match="não possui critérios"):
        iniciar_auditoria(projeto, [pagina], base_vazia, auditor)


@pytest.mark.django_db
def test_registrar_avaliacao_rejeita_criterio_fora_da_base(auditoria, auditor):
    criterio_externo = _criar_criterio("C99")
    pagina = auditoria.paginas.first()

    with pytest.raises(ValidationError, match="não pertence à base normativa"):
        registrar_avaliacao(auditoria, criterio_externo, pagina, auditor, DadosAvaliacao(status="CONFORME"))


@pytest.mark.django_db
def test_registrar_avaliacao_rejeita_pagina_fora_da_auditoria(auditoria, auditor):
    criterio = auditoria.base.criterios.first()
    pagina_externa = Pagina.objects.create(projeto=auditoria.projeto, nome_rota="Página Avulsa", url="https://exemplo.gov.br/avulsa")

    with pytest.raises(ValidationError, match="não faz parte desta auditoria"):
        registrar_avaliacao(auditoria, criterio, pagina_externa, auditor, DadosAvaliacao(status="CONFORME"))


@pytest.mark.django_db
def test_registrar_nao_conformidade_exige_descricao_e_parametros(auditoria, auditor):
    criterio = auditoria.base.criterios.first()
    pagina = auditoria.paginas.first()

    with pytest.raises(ValidationError, match="Descreva a falha encontrada"):
        registrar_avaliacao(
            auditoria,
            criterio,
            pagina,
            auditor,
            DadosAvaliacao(status="NAO_CONFORME", descricao="   ", impacto="ALTO", alcance="PONTUAL"),
        )

    with pytest.raises(ValidationError, match="Informe o impacto e o alcance"):
        registrar_avaliacao(
            auditoria,
            criterio,
            pagina,
            auditor,
            DadosAvaliacao(status="NAO_CONFORME", descricao="Botão sem rótulo", impacto="", alcance="PONTUAL"),
        )
