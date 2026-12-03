from django.apps import AppConfig


class TarefasConfig(AppConfig):
    name = "apps.tarefas"
    verbose_name = "Fila de tarefas"

    def ready(self):
        from django.utils.module_loading import autodiscover_modules

        autodiscover_modules("tarefas")  # cada app registra seus executores em <app>/tarefas.py
