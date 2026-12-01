"""Extensões Flask inicializadas pela application factory."""

from flask_wtf.csrf import CSRFProtect


csrf = CSRFProtect()
