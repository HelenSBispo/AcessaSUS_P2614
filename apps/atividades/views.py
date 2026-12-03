import csv
import datetime
import io

from django.core.paginator import Paginator
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone
from django.views import View

from apps.contas.perfis import PermissaoMixin, filtrar_por_orgao, ve_todos_os_orgaos

from .models import ACOES, RegistroAtividade
from .registro import registrar


def _data(valor: str):
    try:
        return datetime.date.fromisoformat(valor)
    except (TypeError, ValueError):
        return None


class AtividadesView(PermissaoMixin, View):
    acao_requerida = "atividade.consultar"

    def get(self, request):
        qs = filtrar_por_orgao(RegistroAtividade.objects.select_related("orgao"), request.user)
        filtros = {k: request.GET.get(k, "").strip() for k in ("q", "acao", "de", "ate")}
        if filtros["q"]:
            qs = qs.filter(usuario_rotulo__icontains=filtros["q"])
        if filtros["acao"] in ACOES:
            qs = qs.filter(acao=filtros["acao"])
        de, ate = _data(filtros["de"]), _data(filtros["ate"])
        fuso = timezone.get_current_timezone()
        if de:
            qs = qs.filter(momento__gte=datetime.datetime.combine(de, datetime.time.min, fuso))
        if ate:
            qs = qs.filter(momento__lt=datetime.datetime.combine(ate + datetime.timedelta(days=1), datetime.time.min, fuso))
        if request.GET.get("formato") == "csv":
            return self._csv(request, qs)
        pagina = Paginator(qs, 50).get_page(request.GET.get("pagina"))
        consulta = request.GET.copy()
        consulta.pop("pagina", None)
        return render(
            request,
            "atividades/lista.html",
            {
                "pagina": pagina,
                "filtros": filtros,
                "acoes": sorted(ACOES.items(), key=lambda a: a[1]),
                "mostrar_orgao": ve_todos_os_orgaos(request.user),
                "consulta": consulta.urlencode(),
            },
        )

    def _csv(self, request, qs):
        buffer = io.StringIO()
        escritor = csv.writer(buffer, delimiter=";", lineterminator="\r\n")
        escritor.writerow(["Momento", "Usuário", "Órgão", "Ação", "Descrição", "IP"])
        for r in qs[:50000]:
            momento = timezone.localtime(r.momento).strftime("%d/%m/%Y %H:%M:%S")
            linha = [momento, r.usuario_rotulo, r.orgao or "", r.acao_rotulo, r.descricao, r.ip or ""]
            escritor.writerow(["'" + str(v) if str(v)[:1] in "=+-@" else v for v in linha])
        registrar(request, "planilha_exportada", "Trilha de atividades em CSV")
        resposta = HttpResponse(("﻿" + buffer.getvalue()).encode("utf-8"), content_type="text/csv; charset=utf-8")
        resposta["Content-Disposition"] = 'attachment; filename="acessasus-atividades.csv"'
        return resposta
