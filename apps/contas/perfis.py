"""Perfis de acesso e matriz de permissões do MVP (RN05, RF006, ADR-04)."""

from __future__ import annotations

import logging

from django.contrib.auth.mixins import AccessMixin
from django.core.exceptions import PermissionDenied

logger = logging.getLogger("acessasus.acesso")

AUDITOR = "Auditor"
GESTOR_TI = "Gestor de TI"
PERFIS = (AUDITOR, GESTOR_TI)

# Ação -> perfis com permissão. "próprias" é verificado nas views pelo dono da auditoria.
MATRIZ_PERMISSOES: dict[str, set[str]] = {
    "projeto.editar": {AUDITOR},
    "projeto.ver": {AUDITOR, GESTOR_TI},
    "auditoria.executar": {AUDITOR},
    "auditoria.consultar": {AUDITOR, GESTOR_TI},
    "relatorio.exportar": {AUDITOR, GESTOR_TI},
    "usuario.gerenciar": {GESTOR_TI},  # RF007: aprovar cadastros e alterar perfis
    "checklist.gerenciar": {GESTOR_TI},  # versões do checklist (compartilhado por todos os órgãos)
    "correcao.gerenciar": {AUDITOR, GESTOR_TI},  # plano de correção das não conformidades
    "atividade.consultar": {GESTOR_TI},  # trilha de atividades do órgão
    "orgao.gerenciar": set(),  # somente superusuário (administrador da plataforma)
}


def perfil_de(usuario) -> str | None:
    if not getattr(usuario, "is_authenticated", False):
        return None
    nomes = set(usuario.groups.values_list("name", flat=True))
    for perfil in PERFIS:
        if perfil in nomes:
            return perfil
    return None


def orgao_de(usuario):
    """Órgão do usuário (None para anônimo ou sem vínculo). O resultado fica guardado no objeto."""
    if not getattr(usuario, "is_authenticated", False):
        return None
    if not hasattr(usuario, "_orgao_cache"):
        from .models import PerfilUsuario

        perfil = PerfilUsuario.objects.select_related("orgao").filter(usuario_id=usuario.pk).first()
        usuario._orgao_cache = perfil.orgao if perfil else None
    return usuario._orgao_cache


def definir_orgao(usuario, orgao) -> None:
    from .models import PerfilUsuario

    PerfilUsuario.objects.update_or_create(usuario=usuario, defaults={"orgao": orgao})
    usuario._orgao_cache = orgao


def ve_todos_os_orgaos(usuario) -> bool:
    return bool(getattr(usuario, "is_superuser", False))


def filtrar_por_orgao(qs, usuario, campo: str = "orgao"):
    """Restringe a consulta ao órgão do usuário; superusuário vê tudo; sem órgão, nada."""
    if ve_todos_os_orgaos(usuario):
        return qs
    orgao = orgao_de(usuario)
    if orgao is None:
        return qs.none()
    return qs.filter(**{campo: orgao})


def mesmo_orgao(usuario, orgao_id) -> bool:
    if ve_todos_os_orgaos(usuario):
        return True
    orgao = orgao_de(usuario)
    return orgao is not None and orgao.pk == orgao_id


def definir_perfil(usuario, perfil: str) -> None:
    """Deixa o usuário em exatamente um dos perfis do MVP."""
    from django.contrib.auth.models import Group

    if perfil not in PERFIS:
        raise ValueError(f"Perfil inválido: {perfil!r}")
    usuario.groups.remove(*Group.objects.filter(name__in=PERFIS).exclude(name=perfil))
    usuario.groups.add(Group.objects.get_or_create(name=perfil)[0])


def possui_permissao(usuario, acao: str) -> bool:
    if getattr(usuario, "is_superuser", False):
        return True
    return perfil_de(usuario) in MATRIZ_PERMISSOES.get(acao, set())


def negar(usuario, acao: str):
    logger.warning("acesso negado usuario=%s acao=%s", getattr(usuario, "pk", None), acao)
    raise PermissionDenied


class PermissaoMixin(AccessMixin):
    """Exige login e a ação informada em `acao_requerida`."""

    acao_requerida: str = ""

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if not possui_permissao(request.user, self.acao_requerida):
            negar(request.user, self.acao_requerida)
        return super().dispatch(request, *args, **kwargs)


def pode_ver_auditoria(usuario, auditoria) -> bool:
    """Auditor vê as auditorias de que participa; Gestor de TI vê todas as do seu órgão."""
    if getattr(usuario, "is_superuser", False):
        return True
    if not mesmo_orgao(usuario, auditoria.projeto.orgao_id):
        return False
    perfil = perfil_de(usuario)
    if perfil == GESTOR_TI:
        return True
    return perfil == AUDITOR and auditoria.participa(usuario)
