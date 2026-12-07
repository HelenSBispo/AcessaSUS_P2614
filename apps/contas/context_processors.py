from django.conf import settings

from .models import Cadastro
from .perfis import filtrar_por_orgao, orgao_de, perfil_de, possui_permissao


def perfil(request):
    usuario = getattr(request, "user", None)
    autenticado = bool(usuario) and usuario.is_authenticated
    gerencia = autenticado and possui_permissao(usuario, "usuario.gerenciar")
    return {
        "perfil_usuario": perfil_de(usuario) if usuario else None,
        "pode_editar_projeto": autenticado and possui_permissao(usuario, "projeto.editar"),
        "pode_executar_auditoria": autenticado and possui_permissao(usuario, "auditoria.executar"),
        "pode_gerenciar_usuarios": gerencia,
        "pode_ver_atividades": autenticado and possui_permissao(usuario, "atividade.consultar"),
        "n_cadastros_pendentes": (
            filtrar_por_orgao(Cadastro.objects.filter(situacao=Cadastro.PENDENTE), usuario).count() if gerencia else 0
        ),
        "orgao_usuario": orgao_de(usuario) if autenticado else None,
        "e_administrador": autenticado and usuario.is_superuser,
    }


def sistema(request):
    """Versão e ambiente em execução, exibidos no menu e na tela de entrada."""
    return {
        "versao_sistema": settings.ACESSASUS_VERSAO,
        "ambiente_sistema": settings.ACESSASUS_AMBIENTE,
        "modo_demo": settings.ACESSASUS_MODO_DEMO,
    }
