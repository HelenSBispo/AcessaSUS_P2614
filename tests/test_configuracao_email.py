"""Leitura das variáveis de e-mail em config/settings.py (TLS × SSL, backend automático, Gmail)."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
CAMPOS = ["EMAIL_BACKEND", "EMAIL_PORT", "EMAIL_USE_TLS", "EMAIL_USE_SSL", "EMAIL_HOST_PASSWORD", "DEFAULT_FROM_EMAIL"]


def _configuracao(**variaveis):
    """Importa config.settings num processo novo, só com as variáveis informadas."""
    ambiente = {k: v for k, v in os.environ.items() if not k.startswith(("DJANGO_", "POSTGRES_"))}
    ambiente.update(ACESSASUS_SEM_DOTENV="1", DJANGO_DEBUG="1", **variaveis)
    codigo = f"import json, config.settings as s; print(json.dumps({{c: str(getattr(s, c)) for c in {CAMPOS!r}}}))"
    r = subprocess.run([sys.executable, "-c", codigo], cwd=RAIZ, env=ambiente, capture_output=True, text=True, check=False)  # noqa: S603
    return r


def _ok(**variaveis) -> dict:
    r = _configuracao(**variaveis)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_sem_servidor_usa_console():
    assert "console" in _ok()["EMAIL_BACKEND"]


def test_com_servidor_usa_smtp_automaticamente():
    c = _ok(DJANGO_EMAIL_HOST="smtp.exemplo.org", DJANGO_EMAIL_HOST_USER="sistema@exemplo.org")
    assert c["EMAIL_BACKEND"] == "apps.contas.email.SMTPBackend"
    assert c["EMAIL_USE_TLS"] == "True" and c["EMAIL_USE_SSL"] == "False"
    assert c["DEFAULT_FROM_EMAIL"] == "AcessaSUS <sistema@exemplo.org>"


@pytest.mark.parametrize(
    "porta, tls, ssl_",
    [("587", "True", "False"), ("465", "False", "True"), ("25", "False", "False"), ("1025", "False", "False")],
)
def test_seguranca_escolhida_pela_porta(porta, tls, ssl_):
    c = _ok(DJANGO_EMAIL_HOST="smtp.exemplo.org", DJANGO_EMAIL_PORT=porta, DJANGO_EMAIL_USE_TLS="", DJANGO_EMAIL_USE_SSL="")
    assert (c["EMAIL_USE_TLS"], c["EMAIL_USE_SSL"]) == (tls, ssl_)


def test_tls_e_ssl_juntos_e_recusado():
    r = _configuracao(DJANGO_EMAIL_HOST="smtp.exemplo.org", DJANGO_EMAIL_USE_TLS="1", DJANGO_EMAIL_USE_SSL="1")
    assert r.returncode != 0 and "não os dois" in r.stderr


def test_senha_de_app_do_gmail_sem_espacos():
    c = _ok(DJANGO_EMAIL_HOST="smtp.gmail.com", DJANGO_EMAIL_HOST_PASSWORD="abcd efgh ijkl mnop")
    assert c["EMAIL_HOST_PASSWORD"] == "abcdefghijklmnop"


def test_nome_antigo_da_variavel_de_senha_continua_valendo():
    assert _ok(DJANGO_EMAIL_HOST="smtp.exemplo.org", DJANGO_EMAIL_PASSWORD="antiga")["EMAIL_HOST_PASSWORD"] == "antiga"


def test_porta_vazia_usa_587():
    assert _ok(DJANGO_EMAIL_PORT="")["EMAIL_PORT"] == "587"
