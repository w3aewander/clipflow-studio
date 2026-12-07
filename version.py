"""
Informações de Versão e Autoria do Aplicativo
Centraliza metadados do projeto para exibição na interface, console e empacotamento.
"""

__app_name__ = "ClipFlow Studio"
__tagline__ = "Estúdio de Unificação de Clipes com Narração Neural IA e Telas Finais"
__version__ = "1.1.0"
__author__ = "Wanderlei Silva do Carmo"
__author_email__ = "contato@tecnologiaws.com.br"
__author_role__ = "Eng. Arq. Software"
__copyright__ = "2026 Wanderlei Silva do Carmo"
__license__ = "Proprietário / Open-Source Comunitário"

def get_author_full_credit() -> str:
    return f"{__author__} <{__author_email__}>, {__author_role__}"

def get_app_title() -> str:
    return f"{__app_name__} v{__version__} - {__tagline__}"
