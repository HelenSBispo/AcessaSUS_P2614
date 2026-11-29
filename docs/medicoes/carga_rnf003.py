"""Ensaio de carga do RNF003 (QS-05/QS-08) e verificação do bloqueio entre processos (QS-09).

Pré-requisito: aplicação rodando com Gunicorn (ex.: 3 workers) e `seed_demo` aplicado.
Uso:
    python docs/medicoes/carga_rnf003.py --base http://127.0.0.1:8000 --saida docs/medicoes/carga_p4.json

Mede o tempo de resposta (média e p95) de:
  1. GET do checklist e da consulta (200 requisições, concorrência 50);
  2. POST de exportação do PDF com documento "frio" (removido antes da rodada) e "quente"
     (já gerado), nas concorrências 1, 5, 10 e 50;
  3. Seis tentativas de login com senha errada distribuídas entre os workers (a 6ª deve vir bloqueada).
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import statistics
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor

import requests

SENHA = os.environ.get("DEMO_SENHA", "Demo@AcessaSUS2026")


def sessao(base: str, email: str) -> requests.Session:
    s = requests.Session()
    pagina = s.get(f"{base}/contas/entrar/")
    token = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', pagina.text).group(1)
    r = s.post(f"{base}/contas/entrar/", data={"username": email, "password": SENHA, "csrfmiddlewaretoken": token}, allow_redirects=False)
    assert r.status_code == 302, f"login falhou para {email}: {r.status_code}"
    return s


def csrf(s: requests.Session, base: str, caminho: str) -> str:
    return re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', s.get(base + caminho).text).group(1)


def p95(valores: list[float]) -> float:
    ordenados = sorted(valores)
    return ordenados[max(0, int(round(0.95 * len(ordenados))) - 1)]


def rodada(func, total: int, concorrencia: int) -> dict:
    def medir(_):
        inicio = time.perf_counter()
        ok = func()
        return time.perf_counter() - inicio, ok

    with ThreadPoolExecutor(max_workers=concorrencia) as ex:
        resultados = list(ex.map(medir, range(total)))
    tempos = [t for t, _ in resultados]
    return {
        "requisicoes": total,
        "concorrencia": concorrencia,
        "sucesso": sum(1 for _, ok in resultados if ok),
        "media_s": round(statistics.mean(tempos), 3),
        "p95_s": round(p95(tempos), 3),
        "max_s": round(max(tempos), 3),
    }


def limpar_documentos(manage: str, settings_env: dict) -> None:
    codigo = (
        "from apps.relatorios.models import DocumentoRelatorio as D\n"
        "for d in D.objects.all():\n    d.arquivo.delete(save=False); d.delete()"
    )
    # Na versão do P3 o modelo não existe (o PDF era sempre gerado): a limpeza é ignorada.
    subprocess.run(["python", manage, "shell", "-c", codigo], check=False, env=settings_env, capture_output=True)  # noqa: S603,S607


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8000")
    ap.add_argument("--auditoria-concluida", type=int, default=1)
    ap.add_argument("--auditoria-andamento", type=int, default=2)
    ap.add_argument("--manage", default="manage.py")
    ap.add_argument("--saida", default="")
    args = ap.parse_args()
    base = args.base.rstrip("/")
    env = dict(os.environ)

    gestor = sessao(base, "gestor@exemplo.org")
    resultado = {
        "data": time.strftime("%Y-%m-%d %H:%M"),
        "ambiente": {"python": platform.python_version(), "so": platform.platform(), "cpus": os.cpu_count(), "base": base},
        "get": {},
        "pdf_frio": [],
        "pdf_quente": [],
    }
    resultado["get"]["checklist"] = rodada(
        lambda: gestor.get(f"{base}/auditorias/{args.auditoria_andamento}/").status_code == 200, total=200, concorrencia=50
    )
    resultado["get"]["consulta"] = rodada(
        lambda: gestor.get(f"{base}/relatorios/{args.auditoria_concluida}/").status_code == 200, total=200, concorrencia=50
    )

    token = csrf(gestor, base, f"/relatorios/{args.auditoria_concluida}/")
    url_pdf = f"{base}/relatorios/{args.auditoria_concluida}/exportar/pdf/"

    def exportar():
        r = gestor.post(url_pdf, data={"csrfmiddlewaretoken": token}, headers={"Referer": base + "/"})
        return r.status_code == 200 and r.content.startswith(b"%PDF")

    for c in (1, 5, 10, 50):
        limpar_documentos(args.manage, env)
        resultado["pdf_frio"].append(rodada(exportar, total=c, concorrencia=c))
    exportar()  # garante o documento gerado
    for c in (1, 5, 10, 50):
        resultado["pdf_quente"].append(rodada(exportar, total=max(c, 10), concorrencia=c))

    # QS-09: tentativas distribuídas entre workers (cada uma em uma conexão nova)
    codigos = []
    for _ in range(6):
        s = requests.Session()
        tok = csrf(s, base, "/contas/entrar/")
        r = s.post(f"{base}/contas/entrar/", data={"username": "auditora@exemplo.org", "password": "errada", "csrfmiddlewaretoken": tok})
        codigos.append("bloqueado" if "bloqueado temporariamente" in r.text else "senha inválida")
    resultado["bloqueio_entre_workers"] = codigos

    texto = json.dumps(resultado, ensure_ascii=False, indent=2)
    print(texto)
    if args.saida:
        with open(args.saida, "w", encoding="utf-8") as f:
            f.write(texto + "\n")


if __name__ == "__main__":
    main()
