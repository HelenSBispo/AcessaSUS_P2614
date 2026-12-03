"""Log estruturado em JSON (ACESSASUS_LOG_JSON=1): uma linha por evento, pronta para Loki/ELK/CloudWatch."""

import json
import logging
from datetime import UTC, datetime


class FormatadorJSON(logging.Formatter):
    CAMPOS_PADRAO = set(vars(logging.makeLogRecord({})))

    def format(self, registro: logging.LogRecord) -> str:
        evento = {
            "momento": datetime.fromtimestamp(registro.created, UTC).isoformat(),
            "nivel": registro.levelname,
            "logger": registro.name,
            "mensagem": registro.getMessage(),
        }
        for chave, valor in vars(registro).items():  # campos extras passados com extra={...}
            if chave not in self.CAMPOS_PADRAO and not chave.startswith("_"):
                evento[chave] = valor if isinstance(valor, str | int | float | bool | None) else str(valor)
        if registro.exc_info:
            evento["excecao"] = self.formatException(registro.exc_info)
        return json.dumps(evento, ensure_ascii=False)
