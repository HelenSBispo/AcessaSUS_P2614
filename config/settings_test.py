"""Configuração usada pelos testes automatizados (pytest/CI)."""

import os
import tempfile

os.environ["ACESSASUS_SEM_DOTENV"] = "1"  # os testes não leem o .env local
os.environ.setdefault("DJANGO_SECRET_KEY", "chave-somente-para-testes")
os.environ.setdefault("DJANGO_DEBUG", "0")

from .settings import *  # noqa: E402,F403

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]  # apenas acelera os testes
MEDIA_ROOT = tempfile.mkdtemp(prefix="acessasus-media-")
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
ALLOWED_HOSTS = ["*"]
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
DEFAULT_FROM_EMAIL = "AcessaSUS <noreply@acessasus.local>"
ACESSASUS_URL_PUBLICA = ""
EXIGIR_ACEITE_TERMO = False  # os testes específicos de LGPD ligam
DOIS_FATORES_GESTOR = "opcional"
