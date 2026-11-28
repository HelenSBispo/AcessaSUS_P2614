from django.apps import AppConfig


class RelatoriosConfig(AppConfig):
    name = "apps.relatorios"
    verbose_name = "Relatórios"

    def ready(self):
        from apps.auditorias.sinais import auditoria_concluida, severidade_recalculada

        from .geracao import invalidar_documentos, preparar_documentos

        def ao_concluir(sender, auditoria, base_url, **kwargs):
            preparar_documentos(auditoria, base_url)  # aquecimento do relatório (RA-01)

        def ao_recalcular(sender, auditoria, **kwargs):
            return invalidar_documentos(auditoria)  # documento gravado ficou desatualizado (DT-04)

        auditoria_concluida.connect(ao_concluir, weak=False, dispatch_uid="relatorios.aquecer")
        severidade_recalculada.connect(ao_recalcular, weak=False, dispatch_uid="relatorios.invalidar")
