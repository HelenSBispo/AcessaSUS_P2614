"""Ajustes comuns aos formulários da interface."""


class SemDoisPontos:
    """Rótulos sem o “:” automático do Django (texto mais limpo para leitores de tela e visualmente)."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("label_suffix", "")
        super().__init__(*args, **kwargs)
