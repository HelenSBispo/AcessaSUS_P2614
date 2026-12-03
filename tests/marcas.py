"""Marcas compartilhadas pelos testes."""

import pytest


def _weasyprint_disponivel() -> bool:
    try:
        import weasyprint  # noqa: F401
    except OSError:  # Windows/macOS sem as bibliotecas Pango/GTK
        return False
    return True


requer_pdf = pytest.mark.skipif(
    not _weasyprint_disponivel(), reason="WeasyPrint sem as bibliotecas do sistema (Pango); o PDF é testado no CI e no Docker."
)
