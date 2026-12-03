"""RA-01 / ADR-05 revisado — documento gerado uma vez por auditoria concluída e reutilizado."""

import pytest
from django.urls import reverse

from apps.auditorias.servicos import DadosAvaliacao, concluir_auditoria, registrar_avaliacao
from apps.relatorios.geracao import invalidar_documentos, obter_documento
from apps.relatorios.models import DocumentoRelatorio, Relatorio
from tests.marcas import requer_pdf


@pytest.fixture
def concluida(auditoria, auditor):
    for p in auditoria.paginas.all():
        for c in auditoria.base.criterios.all():
            registrar_avaliacao(auditoria, c, p, auditor, DadosAvaliacao(status="CONFORME"))
    concluir_auditoria(auditoria)
    return auditoria


@pytest.mark.parametrize("formato", [pytest.param("pdf", marks=requer_pdf), "html"])
def test_segunda_exportacao_reutiliza_documento(cliente_gestor, concluida, formato, monkeypatch):
    url = reverse("relatorios:exportar", args=[concluida.pk, formato])
    primeira = cliente_gestor.post(url)
    assert primeira.status_code == 200

    def nao_deve_gerar(*a, **k):
        raise AssertionError("o documento deveria ter sido reutilizado")

    monkeypatch.setattr("apps.relatorios.geracao._gerar", nao_deve_gerar)
    segunda = cliente_gestor.post(url)
    assert segunda.status_code == 200 and segunda.content == primeira.content
    assert list(Relatorio.objects.order_by("data_geracao").values_list("reutilizado", flat=True)) == [False, True]
    assert DocumentoRelatorio.objects.filter(auditoria=concluida).count() == 1


@requer_pdf
def test_conclusao_pela_tela_ja_prepara_os_documentos(cliente_auditor, auditoria, auditor):
    for p in auditoria.paginas.all():
        for c in auditoria.base.criterios.all():
            registrar_avaliacao(auditoria, c, p, auditor, DadosAvaliacao(status="CONFORME"))
    r = cliente_auditor.post(reverse("auditorias:concluir", args=[auditoria.pk]))
    assert r.status_code == 302
    assert set(DocumentoRelatorio.objects.filter(auditoria=auditoria).values_list("formato", flat=True)) == {"PDF", "HTML"}


def test_falha_no_aquecimento_nao_impede_conclusao(cliente_auditor, auditoria, auditor, monkeypatch):
    for p in auditoria.paginas.all():
        for c in auditoria.base.criterios.all():
            registrar_avaliacao(auditoria, c, p, auditor, DadosAvaliacao(status="CONFORME"))
    monkeypatch.setattr("apps.relatorios.geracao.gerar_pdf", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("sem Pango")))
    r = cliente_auditor.post(reverse("auditorias:concluir", args=[auditoria.pk]))
    auditoria.refresh_from_db()
    assert r.status_code == 302 and auditoria.concluida
    assert not DocumentoRelatorio.objects.filter(formato="PDF").exists()


def test_documento_nao_e_gerado_para_auditoria_em_andamento(auditoria):
    with pytest.raises(ValueError):
        obter_documento(auditoria, "HTML", "http://testserver/")


def test_arquivo_perdido_e_regerado(concluida):
    conteudo, reutilizado = obter_documento(concluida, "HTML", "http://testserver/")
    assert not reutilizado
    doc = DocumentoRelatorio.objects.get()
    doc.arquivo.storage.delete(doc.arquivo.name)  # simula perda do volume
    conteudo2, reutilizado2 = obter_documento(concluida, "HTML", "http://testserver/")
    assert not reutilizado2 and conteudo2.startswith(b"<!DOCTYPE html>")
    assert DocumentoRelatorio.objects.count() == 1


def test_invalidar_remove_registro_e_arquivo(concluida):
    obter_documento(concluida, "HTML", "http://testserver/")
    doc = DocumentoRelatorio.objects.get()
    nome, storage = doc.arquivo.name, doc.arquivo.storage
    assert invalidar_documentos(concluida) == 1
    assert not DocumentoRelatorio.objects.exists() and not storage.exists(nome)


def test_medir_objetivos(cliente_auditor, auditoria, auditor):
    import json
    from io import StringIO

    from django.core.management import call_command

    for p in auditoria.paginas.all():
        for c in auditoria.base.criterios.all():
            registrar_avaliacao(auditoria, c, p, auditor, DadosAvaliacao(status="CONFORME"))
    cliente_auditor.post(reverse("auditorias:concluir", args=[auditoria.pk]))
    saida = StringIO()
    call_command("medir_objetivos", "--json", stdout=saida)
    dados = json.loads(saida.getvalue())
    assert dados["obj01a"] == {"concluidas": 1, "sem_pendencias": 1}
    assert dados["obj02"]["sem_evidencia"] == 0
    assert dados["obj03a"]["auditorias_medidas"] == 1 and dados["obj03a"]["maximo_s"] < 60
