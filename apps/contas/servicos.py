"""Casos de uso de contas: autocadastro e análise pelo Gestor de TI (RF007, UC-07)."""

from __future__ import annotations

import logging

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .models import Cadastro
from .perfis import GESTOR_TI, PERFIS, definir_orgao, definir_perfil

logger = logging.getLogger("acessasus.acesso")


@transaction.atomic
def solicitar_cadastro(*, email: str, senha: str, nome: str, sobrenome: str, perfil: str, orgao=None, instituicao: str = "") -> Cadastro:
    if perfil not in PERFIS:
        raise ValidationError("Perfil inválido.")
    if orgao is not None and not orgao.ativo:
        raise ValidationError("Este órgão não aceita novos cadastros.")
    email = email.strip().lower()
    User = get_user_model()
    if User.objects.filter(username__iexact=email).exists():
        raise ValidationError("Já existe uma conta com este e-mail.")
    usuario = User(username=email, email=email, first_name=nome.strip(), last_name=sobrenome.strip(), is_active=False)
    usuario.set_password(senha)
    usuario.save()
    definir_orgao(usuario, orgao)
    cadastro = Cadastro.objects.create(usuario=usuario, perfil_solicitado=perfil, orgao=orgao, instituicao=instituicao.strip())
    logger.info("cadastro solicitado usuario=%s perfil=%s", usuario.pk, perfil)
    return cadastro


@transaction.atomic
def aprovar_cadastro(cadastro: Cadastro, perfil: str, analista) -> Cadastro:
    if not cadastro.pendente:
        raise ValidationError("Este cadastro já foi analisado.")
    usuario = cadastro.usuario
    definir_perfil(usuario, perfil)
    if cadastro.orgao_id:
        definir_orgao(usuario, cadastro.orgao)
    usuario.is_active = True
    usuario.save(update_fields=["is_active"])
    cadastro.situacao, cadastro.analisado_por, cadastro.analisado_em = Cadastro.APROVADO, analista, timezone.now()
    cadastro.save(update_fields=["situacao", "analisado_por", "analisado_em"])
    logger.info("cadastro aprovado usuario=%s perfil=%s por=%s", usuario.pk, perfil, analista.pk)
    return cadastro


@transaction.atomic
def recusar_cadastro(cadastro: Cadastro, analista) -> Cadastro:
    if not cadastro.pendente:
        raise ValidationError("Este cadastro já foi analisado.")
    cadastro.situacao, cadastro.analisado_por, cadastro.analisado_em = Cadastro.RECUSADO, analista, timezone.now()
    cadastro.save(update_fields=["situacao", "analisado_por", "analisado_em"])
    logger.info("cadastro recusado usuario=%s por=%s", cadastro.usuario_id, analista.pk)
    return cadastro


@transaction.atomic
def alterar_usuario(usuario, *, perfil: str, ativo: bool, analista) -> None:
    if usuario.pk == analista.pk and (not ativo or perfil != GESTOR_TI):
        raise ValidationError("Você não pode desativar a própria conta nem remover o próprio perfil de Gestor de TI.")
    definir_perfil(usuario, perfil)
    usuario.is_active = ativo
    usuario.save(update_fields=["is_active"])
    cadastro = Cadastro.objects.filter(usuario=usuario, situacao=Cadastro.PENDENTE).first()
    if cadastro and ativo:  # ativar por aqui também conta como aprovação do cadastro
        cadastro.situacao, cadastro.analisado_por, cadastro.analisado_em = Cadastro.APROVADO, analista, timezone.now()
        cadastro.save(update_fields=["situacao", "analisado_por", "analisado_em"])
    logger.info("usuario alterado usuario=%s perfil=%s ativo=%s por=%s", usuario.pk, perfil, ativo, analista.pk)
