"""Bases já existentes: cria um órgão padrão e vincula a ele usuários, cadastros e projetos (ADR-09)."""

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

NOME_PADRAO = "Órgão principal"


def vincular_ao_orgao_padrao(apps, schema_editor):
    Orgao = apps.get_model("contas", "Orgao")
    PerfilUsuario = apps.get_model("contas", "PerfilUsuario")
    Cadastro = apps.get_model("contas", "Cadastro")
    Projeto = apps.get_model("projetos", "Projeto")
    User = apps.get_model(*settings.AUTH_USER_MODEL.split("."))
    usuarios = User.objects.filter(is_superuser=False)
    if not (usuarios.exists() or Projeto.objects.exists()):
        return  # banco novo: os órgãos são criados pelo administrador
    orgao, _ = Orgao.objects.get_or_create(nome=NOME_PADRAO)
    for usuario in usuarios:
        perfil, _ = PerfilUsuario.objects.get_or_create(usuario=usuario)
        if perfil.orgao_id is None:
            perfil.orgao = orgao
            perfil.save(update_fields=["orgao"])
    Cadastro.objects.filter(orgao__isnull=True).update(orgao=orgao)
    Projeto.objects.filter(orgao__isnull=True).update(orgao=orgao)


class Migration(migrations.Migration):
    dependencies = [
        ("contas", "0003_orgao_cadastro_orgao_perfilusuario"),
        ("projetos", "0002_projeto_orgao_alter_projeto_esfera_orgao"),
    ]

    operations = [
        migrations.RunPython(vincular_ao_orgao_padrao, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="projeto",
            name="orgao",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT, related_name="projetos", to="contas.orgao", verbose_name="órgão"
            ),
        ),
    ]
