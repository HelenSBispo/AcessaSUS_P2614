from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.dispatch import receiver

from .registro import registrar


@receiver(user_logged_in)
def _entrou(sender, request, user, **kwargs):
    registrar(request, "login", usuario=user)


@receiver(user_logged_out)
def _saiu(sender, request, user, **kwargs):
    if user is not None:
        registrar(request, "logout", usuario=user)


@receiver(user_login_failed)
def _falhou(sender, credentials, request=None, **kwargs):
    registrar(request, "login_falhou", rotulo=str(credentials.get("username", ""))[:254])
