"""Validação de URLs auditadas (RN04 — sem dados pessoais de pacientes)."""

import re
from urllib.parse import parse_qsl, unquote, urlparse

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator

# Parâmetros que costumam carregar identificação pessoal.
PARAMETROS_PESSOAIS = {
    "cpf",
    "cns",
    "cartao_sus",
    "cartaosus",
    "rg",
    "nome",
    "nome_paciente",
    "paciente",
    "email",
    "e-mail",
    "telefone",
    "celular",
    "nascimento",
    "data_nascimento",
    "dtnasc",
    "prontuario",
    "matricula",
    "mae",
    "nome_mae",
}


# RA-04 (P4): além do nome do parâmetro, recusa valores com formato de CPF ou CNS,
# em qualquer parte da URL — cobre parâmetros com nomes não previstos na lista.
PADRAO_CPF = re.compile(r"(?<!\d)\d{3}\.?\d{3}\.?\d{3}-?\d{2}(?!\d)")
PADRAO_CNS = re.compile(r"(?<!\d)[1-9]\d{14}(?!\d)")
PADRAO_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")


def _recusar(motivo: str):
    raise ValidationError(
        "URL recusada: %(motivo)s. Cadastre uma página sem dados de pacientes (RN04).",
        code="dado_pessoal",
        params={"motivo": motivo},
    )


def validar_url_sem_dado_pessoal(url: str) -> None:
    URLValidator(schemes=["http", "https"])(url)
    partes = urlparse(url)
    if partes.username:
        _recusar("contém credenciais embutidas (usuário/senha)")
    for nome, _valor in parse_qsl(partes.query, keep_blank_values=True):
        if nome.strip().lower() in PARAMETROS_PESSOAIS:
            _recusar(f"contém parâmetro de identificação pessoal ({nome})")
    trecho = unquote(f"{partes.path}?{partes.query}#{partes.fragment}")
    if PADRAO_CPF.search(trecho):
        _recusar("contém um número com formato de CPF")
    if PADRAO_CNS.search(trecho):
        _recusar("contém um número com formato de Cartão Nacional de Saúde (CNS)")
    if PADRAO_EMAIL.search(trecho):
        _recusar("contém um endereço de e-mail")
