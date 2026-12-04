"""
Golden Bite Django project package.
Includes a targeted Python 3.14 compatibility fix for Django 5.1's
BaseContext.__copy__ (fixed upstream in Django 5.2).
"""

import sys


def _apply_py314_django51_compat() -> None:
    if sys.version_info < (3, 14):
        return
    try:
        import django
        from django.template.context import BaseContext

        if django.VERSION >= (5, 2):
            return

        def _safe_base_context_copy(self):
            duplicate = self.__class__.__new__(self.__class__)
            duplicate.__dict__ = self.__dict__.copy()
            duplicate.dicts = self.dicts[:]
            return duplicate

        BaseContext.__copy__ = _safe_base_context_copy
    except Exception:
        pass


_apply_py314_django51_compat()

