from .models import Cadastro
from .perfis import perfil_de, possui_permissao


def perfil(request):
    usuario = getattr(request, "user", None)
    autenticado = bool(usuario) and usuario.is_authenticated
    gerencia = autenticado and possui_permissao(usuario, "usuario.gerenciar")
    return {
        "perfil_usuario": perfil_de(usuario) if usuario else None,
        "pode_editar_projeto": autenticado and possui_permissao(usuario, "projeto.editar"),
        "pode_executar_auditoria": autenticado and possui_permissao(usuario, "auditoria.executar"),
        "pode_gerenciar_usuarios": gerencia,
        "n_cadastros_pendentes": Cadastro.objects.filter(situacao=Cadastro.PENDENTE).count() if gerencia else 0,
    }
