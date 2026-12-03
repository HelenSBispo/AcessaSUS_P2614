"""Depois da auditoria: plano de correção, reauditoria, comparação e evolução do projeto.

O achado (resultado, descrição, severidade, evidências) continua imutável após a conclusão (RN06);
o que muda é só o acompanhamento da correção, que não entra no relatório gerado.
"""

from __future__ import annotations

import datetime
from dataclasses import dataclass, field

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.normas.models import BaseNormativa, CriterioNormativo

from .models import Auditoria, NaoConformidade, ResultadoChecklist

# ------------------------------------------------------------------ plano de correção


@transaction.atomic
def atualizar_correcao(
    nc: NaoConformidade, usuario, *, situacao: str, responsavel: str = "", prazo: datetime.date | None = None, observacao: str = ""
) -> NaoConformidade:
    if not nc.resultado.auditoria.concluida:
        raise ValidationError("O plano de correção começa quando a auditoria é concluída.")
    if situacao not in dict(NaoConformidade.SITUACOES_CORRECAO):
        raise ValidationError("Situação inválida.")
    observacao = observacao.strip()
    if situacao == NaoConformidade.NAO_SERA_CORRIGIDA and not observacao:
        raise ValidationError("Explique na observação por que a falha não será corrigida.", code="justificativa")
    nc.situacao_correcao = situacao
    nc.responsavel_correcao = responsavel.strip()
    nc.prazo_correcao = prazo
    nc.observacao_correcao = observacao
    nc.correcao_atualizada_em = timezone.now()
    nc.correcao_atualizada_por = usuario
    nc.save(
        update_fields=[
            "situacao_correcao",
            "responsavel_correcao",
            "prazo_correcao",
            "observacao_correcao",
            "correcao_atualizada_em",
            "correcao_atualizada_por",
        ]
    )
    return nc


def resumo_correcoes(ncs) -> dict:
    ncs = list(ncs)
    contagem = {s: sum(1 for n in ncs if n.situacao_correcao == s) for s, _ in NaoConformidade.SITUACOES_CORRECAO}
    total = len(ncs)
    resolvidas = contagem[NaoConformidade.CORRIGIDA]
    return {
        "total": total,
        "por_situacao": contagem,
        "atrasadas": sum(1 for n in ncs if n.atrasada),
        "percentual_corrigido": round(100 * resolvidas / total) if total else 0,
    }


# ------------------------------------------------------------------ reauditoria


@transaction.atomic
def iniciar_reauditoria(anterior: Auditoria, usuario, base: BaseNormativa | None = None) -> Auditoria:
    if not anterior.concluida:
        raise ValidationError("Só é possível reauditar uma auditoria concluída.")
    base = base or BaseNormativa.objects.filter(vigente=True).first() or anterior.base
    if not base.publicada:
        raise ValidationError("Escolha uma versão publicada do checklist.")
    nova = Auditoria.objects.create(projeto=anterior.projeto, auditor=usuario, base=base, origem=anterior)
    nova.paginas.set(anterior.paginas.all())
    return nova


# ------------------------------------------------------------------ comparação


CORRIGIDA, PERSISTENTE, NOVA = "CORRIGIDA", "PERSISTENTE", "NOVA"


@dataclass
class ItemComparacao:
    categoria: str
    criterio: CriterioNormativo
    pagina: object
    antes: ResultadoChecklist | None
    depois: ResultadoChecklist | None

    @property
    def severidade_antes(self):
        nc = getattr(self.antes, "nao_conformidade", None) if self.antes else None
        return nc.nivel_severidade if nc else None

    @property
    def severidade_depois(self):
        nc = getattr(self.depois, "nao_conformidade", None) if self.depois else None
        return nc.nivel_severidade if nc else None


@dataclass
class Comparacao:
    anterior: Auditoria
    atual: Auditoria
    itens: list[ItemComparacao] = field(default_factory=list)
    sem_correspondencia: int = 0

    def de(self, categoria: str) -> list[ItemComparacao]:
        return [i for i in self.itens if i.categoria == categoria]

    @property
    def corrigidas(self):
        return self.de(CORRIGIDA)

    @property
    def persistentes(self):
        return self.de(PERSISTENTE)

    @property
    def novas(self):
        return self.de(NOVA)


def _resultados(auditoria: Auditoria) -> list[ResultadoChecklist]:
    return list(auditoria.resultados.select_related("criterio", "pagina", "nao_conformidade"))


def comparar(anterior: Auditoria, atual: Auditoria) -> Comparacao:
    """Pareia os resultados por página e critério.

    Mesma versão do checklist: pelo código. Versões diferentes: pelo código e, se não houver,
    pelo critério WCAG citado (ex.: C04 da v1.0 ↔ 1.1.1 da v2.0).
    """
    depois = {(r.pagina_id, r.criterio.codigo): r for r in _resultados(atual)}
    usados: set[int] = set()
    comparacao = Comparacao(anterior=anterior, atual=atual)
    for r in _resultados(anterior):
        chaves = [r.criterio.codigo, *sorted(r.criterio.codigos_wcag())]
        par = next(
            (depois[(r.pagina_id, c)] for c in chaves if (r.pagina_id, c) in depois and depois[(r.pagina_id, c)].pk not in usados), None
        )
        if par is None:
            comparacao.sem_correspondencia += r.status == ResultadoChecklist.NAO_CONFORME
            continue
        usados.add(par.pk)
        antes_nc = r.status == ResultadoChecklist.NAO_CONFORME
        depois_nc = par.status == ResultadoChecklist.NAO_CONFORME
        if antes_nc and depois_nc:
            comparacao.itens.append(ItemComparacao(PERSISTENTE, par.criterio, par.pagina, r, par))
        elif antes_nc:
            comparacao.itens.append(ItemComparacao(CORRIGIDA, r.criterio, r.pagina, r, par))
        elif depois_nc:
            comparacao.itens.append(ItemComparacao(NOVA, par.criterio, par.pagina, r, par))
    for par in depois.values():
        if par.pk not in usados and par.status == ResultadoChecklist.NAO_CONFORME:
            comparacao.itens.append(ItemComparacao(NOVA, par.criterio, par.pagina, None, par))
    comparacao.itens.sort(key=lambda i: (i.pagina.pk, i.criterio.ordem, i.criterio.codigo))
    return comparacao


@transaction.atomic
def aplicar_reauditoria(atual: Auditoria, usuario) -> dict:
    """Ao concluir uma reauditoria, atualiza o plano de correção da auditoria anterior.

    Falha que sumiu → Corrigida (confirmada); falha marcada como corrigida que continua → reaberta.
    """
    if not atual.origem_id or not atual.concluida:
        return {"corrigidas": 0, "reabertas": 0}
    comparacao = comparar(atual.origem, atual)
    data = timezone.localdate().strftime("%d/%m/%Y")
    corrigidas = reabertas = 0
    for item in comparacao.corrigidas:
        nc = item.antes.nao_conformidade
        if nc.situacao_correcao != NaoConformidade.CORRIGIDA:
            atualizar_correcao(
                nc,
                usuario,
                situacao=NaoConformidade.CORRIGIDA,
                responsavel=nc.responsavel_correcao,
                prazo=nc.prazo_correcao,
                observacao=f"Correção confirmada na reauditoria #{atual.pk} em {data}.",
            )
            corrigidas += 1
    for item in comparacao.persistentes:
        nc = item.antes.nao_conformidade
        if nc.situacao_correcao == NaoConformidade.CORRIGIDA:
            atualizar_correcao(
                nc,
                usuario,
                situacao=NaoConformidade.ABERTA,
                responsavel=nc.responsavel_correcao,
                prazo=nc.prazo_correcao,
                observacao=f"Reaberta: a falha continuou na reauditoria #{atual.pk} em {data}.",
            )
            reabertas += 1
    return {"corrigidas": corrigidas, "reabertas": reabertas}


# ------------------------------------------------------------------ evolução do projeto


@dataclass
class PontoEvolucao:
    auditoria: Auditoria
    avaliados: int
    conformes: int
    nao_aplicaveis: int
    alta: int
    media: int
    baixa: int
    por_principio: dict
    correcao: dict = field(default_factory=dict)  # resumo_correcoes das não conformidades desta auditoria

    @property
    def total_ncs(self) -> int:
        return self.alta + self.media + self.baixa

    @property
    def percentual_conformidade(self) -> int:
        aplicaveis = self.avaliados - self.nao_aplicaveis
        return round(100 * self.conformes / aplicaveis) if aplicaveis else 0


def evolucao(auditorias) -> list[PontoEvolucao]:
    pontos = []
    for a in sorted(auditorias, key=lambda a: a.data_conclusao or a.data_inicio):
        resultados = _resultados(a)
        ncs = [r.nao_conformidade for r in resultados if r.status == ResultadoChecklist.NAO_CONFORME and hasattr(r, "nao_conformidade")]
        por_principio = {p: 0 for p, _ in CriterioNormativo.PRINCIPIOS}
        for r in resultados:
            if r.status == ResultadoChecklist.NAO_CONFORME:
                por_principio[r.criterio.principio] = por_principio.get(r.criterio.principio, 0) + 1
        pontos.append(
            PontoEvolucao(
                auditoria=a,
                avaliados=len(resultados),
                conformes=sum(1 for r in resultados if r.status == ResultadoChecklist.CONFORME),
                nao_aplicaveis=sum(1 for r in resultados if r.status == ResultadoChecklist.NAO_APLICAVEL),
                alta=sum(1 for n in ncs if n.nivel_severidade == "ALTA"),
                media=sum(1 for n in ncs if n.nivel_severidade == "MEDIA"),
                baixa=sum(1 for n in ncs if n.nivel_severidade == "BAIXA"),
                por_principio=por_principio,
                correcao=resumo_correcoes(ncs),
            )
        )
    return pontos
