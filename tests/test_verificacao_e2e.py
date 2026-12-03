"""Verificação automática real: Chromium + axe-core numa página com barreiras conhecidas."""

import http.server
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest

from apps.auditorias import verificacao

pytestmark = pytest.mark.e2e

PAGINA = b"""<!DOCTYPE html><html><head><title>Teste</title></head><body>
<main><h1>Portal de teste</h1><img src="data:image/gif;base64,R0lGODlhAQABAAAAACw=">
<p style="color:#bbb;background:#fff">Texto com pouco contraste</p>
<form><input type="text" name="cpf"></form></main></body></html>"""


class _Servidor(http.server.BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(PAGINA)

    def log_message(self, *args):
        pass


@pytest.fixture
def servidor():
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Servidor)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{s.server_address[1]}/"
    s.shutdown()


def _em_outra_thread(funcao, *args):
    """O worker roda fora de qualquer loop asyncio; aqui o pytest-playwright pode ter um loop ativo."""
    with ThreadPoolExecutor(1) as executor:
        return executor.submit(funcao, *args).result()


def test_axe_encontra_as_barreiras(servidor, settings):
    settings.VERIFICACAO_PERMITIR_REDE_LOCAL = True
    resultado = _em_outra_thread(verificacao.analisar_url, servidor)
    regras = {v["regra"]: v for v in resultado["violacoes"]}
    assert {"image-alt", "color-contrast", "label"} <= set(regras)
    assert "1.1.1" in regras["image-alt"]["wcag"] and "1.4.3" in regras["color-contrast"]["wcag"]
    assert resultado["versao_axe"]


def test_rede_local_bloqueada_em_producao(servidor, settings):
    settings.VERIFICACAO_PERMITIR_REDE_LOCAL = False
    with pytest.raises(verificacao.UrlNaoPermitida):
        _em_outra_thread(verificacao.analisar_url, servidor)
