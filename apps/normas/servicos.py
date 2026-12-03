"""Gestão de versões do checklist (RNF005): rascunho editável → versão publicada imutável.

Regras:
- Só rascunhos podem ter critérios incluídos, alterados ou removidos.
- Versões publicadas nunca mudam, então auditorias antigas continuam reproduzíveis.
- Um critério compartilhado com outra versão é copiado antes de ser alterado no rascunho.
- Só uma versão é vigente (a sugerida ao iniciar auditorias); só versões publicadas podem ser vigentes.
"""

from __future__ import annotations

from dataclasses import dataclass

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .models import BaseNormativa, CriterioNormativo


@dataclass
class DadosCriterio:
    codigo: str
    titulo: str
    orientacao_verificacao: str
    principio: str
    referencias_normativas: str
    nivel_exigido: str


def _exigir_rascunho(base: BaseNormativa) -> None:
    if base.publicada:
        raise ValidationError("Versões publicadas não podem ser alteradas. Crie uma nova versão a partir desta.")


@transaction.atomic
def criar_rascunho(origem: BaseNormativa | None, *, nome: str, versao: str, descricao: str = "") -> BaseNormativa:
    nome, versao = nome.strip(), versao.strip()
    if not nome or not versao:
        raise ValidationError("Informe o nome e o número da versão.")
    if BaseNormativa.objects.filter(versao__iexact=versao).exists():
        raise ValidationError(f"Já existe uma versão {versao}.")
    rascunho = BaseNormativa.objects.create(
        nome=nome,
        versao=versao,
        descricao=descricao.strip(),
        origem=origem,
        publicada=False,
        vigente=False,
        data_publicacao=timezone.localdate(),
    )
    if origem is not None:
        rascunho.criterios.set(origem.criterios.all())  # compartilha até alguém editar (cópia sob demanda)
    return rascunho


def _validar_codigo(base: BaseNormativa, codigo: str, ignorar: CriterioNormativo | None = None) -> str:
    codigo = codigo.strip()
    if not codigo:
        raise ValidationError("Informe o código do critério.")
    repetido = base.criterios.filter(codigo__iexact=codigo)
    if ignorar is not None:
        repetido = repetido.exclude(pk=ignorar.pk)
    if repetido.exists():
        raise ValidationError(f"Esta versão já tem um critério {codigo}.")
    return codigo


def _aplicar(criterio: CriterioNormativo, dados: DadosCriterio, codigo: str) -> None:
    if dados.principio not in dict(CriterioNormativo.PRINCIPIOS):
        raise ValidationError("Princípio inválido.")
    criterio.codigo = codigo
    criterio.titulo = dados.titulo.strip()
    criterio.orientacao_verificacao = dados.orientacao_verificacao.strip()
    criterio.principio = dados.principio
    criterio.referencias_normativas = dados.referencias_normativas.strip()
    criterio.nivel_exigido = dados.nivel_exigido.strip().upper()
    criterio.ordem = CriterioNormativo.ordem_do_codigo(codigo)
    criterio.full_clean()
    criterio.save()


@transaction.atomic
def incluir_criterio(base: BaseNormativa, dados: DadosCriterio) -> CriterioNormativo:
    _exigir_rascunho(base)
    criterio = CriterioNormativo()
    _aplicar(criterio, dados, _validar_codigo(base, dados.codigo))
    base.criterios.add(criterio)
    return criterio


@transaction.atomic
def alterar_criterio(base: BaseNormativa, criterio: CriterioNormativo, dados: DadosCriterio) -> CriterioNormativo:
    _exigir_rascunho(base)
    if not base.criterios.filter(pk=criterio.pk).exists():
        raise ValidationError("O critério não pertence a esta versão.")
    codigo = _validar_codigo(base, dados.codigo, ignorar=criterio)
    if criterio.bases.exclude(pk=base.pk).exists():  # compartilhado com outra versão: copia antes de mudar
        base.criterios.remove(criterio)
        criterio = CriterioNormativo()
        _aplicar(criterio, dados, codigo)
        base.criterios.add(criterio)
        return criterio
    _aplicar(criterio, dados, codigo)
    return criterio


@transaction.atomic
def remover_criterio(base: BaseNormativa, criterio: CriterioNormativo) -> None:
    _exigir_rascunho(base)
    base.criterios.remove(criterio)
    if not criterio.bases.exists():
        criterio.delete()


@transaction.atomic
def publicar(base: BaseNormativa, *, tornar_vigente: bool = True) -> BaseNormativa:
    _exigir_rascunho(base)
    if not base.criterios.exists():
        raise ValidationError("Inclua ao menos um critério antes de publicar.")
    base.publicada = True
    base.data_publicacao = timezone.localdate()
    base.save(update_fields=["publicada", "data_publicacao"])
    if tornar_vigente:
        definir_vigente(base)
    return base


@transaction.atomic
def definir_vigente(base: BaseNormativa) -> BaseNormativa:
    if not base.publicada:
        raise ValidationError("Só versões publicadas podem ser vigentes.")
    BaseNormativa.objects.exclude(pk=base.pk).filter(vigente=True).update(vigente=False)
    base.vigente = True
    base.save(update_fields=["vigente"])
    return base


@transaction.atomic
def excluir_rascunho(base: BaseNormativa) -> None:
    _exigir_rascunho(base)
    criterios = list(base.criterios.all())
    base.delete()
    for criterio in criterios:
        if not criterio.bases.exists():
            criterio.delete()
