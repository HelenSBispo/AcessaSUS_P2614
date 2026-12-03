from django.apps import AppConfig


class AtividadesConfig(AppConfig):
    name = "apps.atividades"
    verbose_name = "Trilha de atividades"

    def ready(self):
        from . import sinais  # noqa: F401
