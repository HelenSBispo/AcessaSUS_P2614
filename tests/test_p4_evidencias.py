"""DT-03 (captura visível com acesso autenticado), DT-06 (sem arquivo órfão) e remoção de evidência (RN02)."""

import os

import pytest
from django.core.exceptions import ValidationError
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from apps.auditorias.models import Evidencia, NaoConformidade
from apps.auditorias.servicos import DadosAvaliacao, registrar_avaliacao

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def _nc(auditoria, auditor, evidencias):
    c, p = auditoria.base.criterios.first(), auditoria.paginas.first()
    return registrar_avaliacao(
        auditoria,
        c,
        p,
        auditor,
        DadosAvaliacao(status="NAO_CONFORME", descricao="Falha", impacto="ALTO", alcance="GLOBAL", evidencias=evidencias),
    )


@pytest.fixture
def com_captura(auditoria, auditor):
    _nc(auditoria, auditor, [(Evidencia.CAPTURA, "", SimpleUploadedFile("tela.png", PNG)), (Evidencia.OBSERVACAO, "obs", None)])
    return Evidencia.objects.get(tipo=Evidencia.CAPTURA)


def test_dono_e_gestor_veem_a_captura(client, auditor, gestor, com_captura):
    url = reverse("auditorias:evidencia_arquivo", args=[com_captura.pk])
    for usuario in (auditor, gestor):
        client.force_login(usuario)
        r = client.get(url)
        assert r.status_code == 200 and r["Content-Type"] == "image/png"
        assert r["X-Content-Type-Options"] == "nosniff"
        assert b"".join(r.streaming_content).startswith(b"\x89PNG")


def test_outro_auditor_e_anonimo_nao_veem(client, outro_auditor, com_captura):
    url = reverse("auditorias:evidencia_arquivo", args=[com_captura.pk])
    assert client.get(url).status_code == 302  # anônimo → login
    client.force_login(outro_auditor)
    assert client.get(url).status_code == 403


def test_evidencia_textual_nao_e_servida_como_arquivo(cliente_auditor, auditoria, auditor):
    _nc(auditoria, auditor, [(Evidencia.OBSERVACAO, "obs", None)])
    ev = Evidencia.objects.get()
    assert cliente_auditor.get(reverse("auditorias:evidencia_arquivo", args=[ev.pk])).status_code == 404


def test_relatorio_exportado_embute_a_captura(auditoria, auditor, com_captura):
    assert com_captura.como_data_uri().startswith("data:image/png;base64,")


def test_rollback_remove_arquivo_gravado(auditoria, auditor, monkeypatch):
    """DT-06: se a transação falha depois do upload, o arquivo não fica órfão no disco."""
    monkeypatch.setattr(NaoConformidade, "verificar_completude", lambda self: False)
    antes = set(_listar())
    with pytest.raises(ValidationError):
        _nc(auditoria, auditor, [(Evidencia.CAPTURA, "", SimpleUploadedFile("tela.png", PNG))])
    assert not Evidencia.objects.exists()
    assert set(_listar()) == antes


def _listar():
    raiz = default_storage.location
    return [os.path.join(d, f) for d, _s, fs in os.walk(raiz) for f in fs]


def test_remover_evidencia_mantem_ao_menos_uma(cliente_auditor, auditoria, auditor, com_captura):
    obs = Evidencia.objects.get(tipo=Evidencia.OBSERVACAO)
    r = cliente_auditor.post(reverse("auditorias:remover_evidencia", args=[obs.pk]))
    assert r.status_code == 302 and not Evidencia.objects.filter(pk=obs.pk).exists()
    r = cliente_auditor.post(reverse("auditorias:remover_evidencia", args=[com_captura.pk]))
    assert Evidencia.objects.filter(pk=com_captura.pk).exists()  # última evidência (RN02)


def test_gestor_nao_remove_evidencia(cliente_gestor, com_captura):
    assert cliente_gestor.post(reverse("auditorias:remover_evidencia", args=[com_captura.pk])).status_code == 403


def test_tela_de_avaliacao_mostra_matriz_e_miniatura(cliente_auditor, auditoria, com_captura):
    c, p = auditoria.base.criterios.first(), auditoria.paginas.first()
    html = cliente_auditor.get(reverse("auditorias:avaliar", args=[auditoria.pk, c.pk, p.pk])).content.decode()
    assert reverse("auditorias:evidencia_arquivo", args=[com_captura.pk]) in html
    assert html.count('data-impacto="') == 12  # 4 impactos × 3 alcances
    assert 'class="n-MEDIA atual"' in html or 'atual"' in html
