"""Direitos do titular (LGPD art. 18): acesso aos dados, correção (nome e e-mail) e eliminação (anonimização).

A conta não é apagada fisicamente: auditorias, avaliações e relatórios são registros de interesse público
e continuam existindo, mas deixam de identificar a pessoa (art. 16, II e IV).
"""

from __future__ import annotations

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core import signing
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .models import AceiteTermo, Cadastro
from .perfis import GESTOR_TI, orgao_de, perfil_de

SAL_TROCA_EMAIL = "acessasus.troca-email"


def registrar_aceite(usuario, ip: str | None = None) -> AceiteTermo:
    aceite, _ = AceiteTermo.objects.get_or_create(usuario=usuario, versao=settings.TERMO_VERSAO, defaults={"ip": ip})
    return aceite


# ------------------------------------------------------------------ acesso


def exportar_dados(usuario) -> dict:
    from apps.atividades.models import RegistroAtividade
    from apps.auditorias.models import Auditoria, ResultadoChecklist

    cadastro = Cadastro.objects.filter(usuario=usuario).first()
    orgao = orgao_de(usuario)
    auditorias = Auditoria.objects.filter(auditor=usuario) | Auditoria.objects.filter(colaboradores=usuario)
    return {
        "gerado_em": timezone.now().isoformat(),
        "conta": {
            "nome": usuario.first_name,
            "sobrenome": usuario.last_name,
            "email": usuario.email,
            "perfil": perfil_de(usuario),
            "orgao": str(orgao) if orgao else None,
            "ativa": usuario.is_active,
            "criada_em": usuario.date_joined.isoformat(),
            "ultimo_acesso": usuario.last_login.isoformat() if usuario.last_login else None,
            "verificacao_em_duas_etapas": hasattr(usuario, "dois_fatores") and usuario.dois_fatores.ativo,
        },
        "cadastro": {
            "perfil_solicitado": cadastro.perfil_solicitado,
            "equipe": cadastro.instituicao,
            "situacao": cadastro.get_situacao_display(),
            "solicitado_em": cadastro.solicitado_em.isoformat(),
            "analisado_em": cadastro.analisado_em.isoformat() if cadastro.analisado_em else None,
        }
        if cadastro
        else None,
        "aceites_do_termo": [{"versao": a.versao, "aceito_em": a.aceito_em.isoformat(), "ip": a.ip} for a in usuario.aceites_termo.all()],
        "auditorias": [
            {
                "id": a.pk,
                "projeto": a.projeto.nome,
                "papel": "responsável" if a.auditor_id == usuario.pk else "coautor",
                "situacao": a.get_status_display(),
                "inicio": a.data_inicio.isoformat(),
                "conclusao": a.data_conclusao.isoformat() if a.data_conclusao else None,
            }
            for a in auditorias.distinct().select_related("projeto")
        ],
        "avaliacoes_registradas": ResultadoChecklist.objects.filter(registrado_por=usuario).count(),
        "atividades": [
            {"momento": r.momento.isoformat(), "acao": r.acao_rotulo, "descricao": r.descricao, "ip": r.ip}
            for r in RegistroAtividade.objects.filter(usuario=usuario).order_by("-momento")[:5000]
        ],
    }


# ------------------------------------------------------------------ correção do e-mail


def gerar_token_troca_email(usuario, novo_email: str) -> str:
    return signing.dumps({"u": usuario.pk, "de": usuario.email, "para": novo_email}, salt=SAL_TROCA_EMAIL)


def validar_novo_email(usuario, novo_email: str) -> str:
    novo_email = novo_email.strip().lower()
    if novo_email == (usuario.email or "").lower():
        raise ValidationError("Este já é o seu e-mail.")
    if get_user_model().objects.filter(username__iexact=novo_email).exclude(pk=usuario.pk).exists():
        raise ValidationError("Já existe uma conta com este e-mail.")
    return novo_email


@transaction.atomic
def confirmar_troca_email(token: str):
    try:
        dados = signing.loads(token, salt=SAL_TROCA_EMAIL, max_age=settings.TROCA_EMAIL_VALIDADE)
    except signing.SignatureExpired as erro:
        raise ValidationError("O link expirou. Peça a troca de e-mail novamente.") from erro
    except signing.BadSignature as erro:
        raise ValidationError("Link inválido.") from erro
    usuario = get_user_model().objects.select_for_update().filter(pk=dados["u"], is_active=True).first()
    if usuario is None or (usuario.email or "").lower() != dados["de"].lower():
        raise ValidationError("Este link não vale mais: o e-mail da conta já foi alterado.")
    novo = validar_novo_email(usuario, dados["para"])
    antigo = usuario.email
    usuario.email = usuario.username = novo
    usuario.save(update_fields=["email", "username"])
    return usuario, antigo


# ------------------------------------------------------------------ eliminação


def unico_gestor_do_orgao(usuario) -> bool:
    if perfil_de(usuario) != GESTOR_TI:
        return False
    orgao = orgao_de(usuario)
    if orgao is None:
        return False
    outros = get_user_model().objects.filter(is_active=True, groups__name=GESTOR_TI, perfil_acessasus__orgao=orgao).exclude(pk=usuario.pk)
    return not outros.exists()


@transaction.atomic
def anonimizar_conta(usuario) -> None:
    from apps.atividades.models import RegistroAtividade

    if usuario.is_superuser:
        raise ValidationError("A conta de administrador da plataforma não pode ser excluída por aqui.")
    if unico_gestor_do_orgao(usuario):
        raise ValidationError("Você é o único Gestor de TI ativo do órgão. Aprove outro Gestor antes de excluir a sua conta.")
    rotulo = f"removido-{usuario.pk}@acessasus.invalid"
    identificadores = {v.lower() for v in (usuario.username, usuario.email) if v}
    usuario.username = rotulo
    usuario.email = ""
    usuario.first_name, usuario.last_name = "Usuário", "removido"
    usuario.is_active = False
    usuario.set_unusable_password()
    usuario.save()
    usuario.groups.clear()
    Cadastro.objects.filter(usuario=usuario).update(instituicao="")
    AceiteTermo.objects.filter(usuario=usuario).delete()
    if hasattr(usuario, "dois_fatores"):
        usuario.dois_fatores.delete()
    RegistroAtividade.objects.filter(usuario=usuario).update(usuario_rotulo=rotulo, ip=None)
    for identificador in identificadores:  # tentativas de login recusadas guardam o e-mail digitado
        RegistroAtividade.objects.filter(usuario__isnull=True, usuario_rotulo__iexact=identificador).update(usuario_rotulo=rotulo, ip=None)
