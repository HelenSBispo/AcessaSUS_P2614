"""RNF004 / RA-04 / RN04"""


# Observação:
# URLs com senha e usuário vazio (ex.: https://:senha@exemplo.gov.br/)
# são rejeitadas previamente pelo URLValidator do Django.
# Portanto, não chegam à verificação de username/password desta função.

import pytest
from django.core.exceptions import ValidationError
from django.urls import reverse

from apps.projetos.validacao import validar_url_sem_dado_pessoal as validar

RECUSADAS = [
    pytest.param("https://joao:senha123@x.gov.br/", id="senha-e-usuario"),
    pytest.param("https://joao@x.gov.br/", id="so-usuario"),
]


@pytest.mark.parametrize("url", RECUSADAS)
def test_url_recusada(url):
    with pytest.raises(ValidationError):
        validar(url)


def test_pagina_com_credenciais_recusada_na_tela_e_nao_grava_nem_exibe_a_senha(cliente_auditor, projeto):
    r = cliente_auditor.post(
        reverse("projetos:detalhe", args=[projeto.pk]), {"nome_rota": "Login", "url": "https://joao:senha123@x.gov.br/"}
    )
    assert r.status_code == 400
    assert "credenciais" in r.content.decode()
    assert b"senha123" not in cliente_auditor.get(reverse("projetos:detalhe", args=[projeto.pk])).content
    assert projeto.paginas.count() == 2


def test_edicao_de_pagina_tambem_recusa_credenciais(cliente_auditor, projeto):
    pagina = projeto.paginas.first()
    r = cliente_auditor.post(
        reverse("projetos:editar_pagina", args=[projeto.pk, pagina.pk]),
        {"nome_rota": pagina.nome_rota, "url": "https://joao:senha123@exemplo.gov.br/"},
    )
    assert r.status_code == 400
    pagina.refresh_from_db()
    assert "senha123" not in pagina.url
    assert projeto.paginas.count() == 2
