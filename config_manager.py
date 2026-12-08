"""
Módulo de Gerenciamento de Configurações e Projetos (Baseado em SQLite3)
Fornece uma camada de abstração limpa, desacoplada e versátil sobre o SQLite3.
Não contém dados pessoais, institucionais ou textos de roteiro chumbados (hardcoded).
"""

from pathlib import Path
from typing import Any, Dict, List, Optional

from database import DatabaseManager, DB_FILE_NAME
from version import __app_name__, __version__, __author__, __author_email__, __author_role__

ROTEIRO_EXEMPLO = """Bem-vindo ao ClipFlow Studio!
Aqui você pode digitar ou colar qualquer roteiro para que a narração neural seja gerada automaticamente.
Ajuste a voz, escolha o formato vertical 9:16 ou horizontal 16:9 e una todos os seus clipes em um único vídeo profissional."""


class ConfigManager:
    """Gerencia projetos e parâmetros persistidos dinamicamente no SQLite3."""

    def __init__(self, base_dir: Optional[Path] = None):
        if base_dir is None:
            self.base_dir = Path(__file__).resolve().parent
        else:
            self.base_dir = Path(base_dir).resolve()

        self.db = DatabaseManager(self.base_dir / DB_FILE_NAME)
        self._projeto_ativo: Dict[str, Any] = {}
        self.load()

    def load(self) -> Dict[str, Any]:
        """Carrega os dados do projeto ativo a partir do banco de dados SQLite."""
        self._projeto_ativo = self.db.obter_projeto_ativo()
        return self._projeto_ativo

    @property
    def data(self) -> Dict[str, Any]:
        """Dicionário de dados do projeto ativo atual."""
        return self._projeto_ativo

    @property
    def projeto_id(self) -> int:
        return self._projeto_ativo.get("id", 1)

    @property
    def projeto_nome(self) -> str:
        return self._projeto_ativo.get("nome", "Projeto Padrão")

    def get(self, key: str, default: Any = None) -> Any:
        return self._projeto_ativo.get(key, default)

    def set(self, key: str, value: Any, auto_save: bool = True):
        self._projeto_ativo[key] = value
        if auto_save:
            self.save()

    def update(self, new_data: Dict[str, Any], auto_save: bool = True):
        self._projeto_ativo.update(new_data)
        if auto_save:
            self.save()

    def save(self):
        """Persiste as alterações do projeto ativo diretamente no SQLite."""
        proj_id = self.projeto_id
        if proj_id:
            self.db.atualizar_projeto(proj_id, self._projeto_ativo)

    # ==================== GESTÃO DE MÚLTIPLOS PROJETOS ====================
    def listar_projetos(self) -> List[Dict[str, Any]]:
        return self.db.listar_projetos()

    def selecionar_projeto(self, projeto_id: int) -> Dict[str, Any]:
        self.db.set_config("projeto_ativo_id", str(projeto_id))
        return self.load()

    def criar_novo_projeto(self, nome: str) -> Dict[str, Any]:
        from database import obter_projeto_padrao
        novo_dados = obter_projeto_padrao(self.base_dir, nome=nome)
        novo_id = self.db.criar_projeto(novo_dados)
        self.db.set_config("projeto_ativo_id", str(novo_id))
        return self.load()

    def duplicar_projeto(self, projeto_id: int, novo_nome: str) -> Optional[Dict[str, Any]]:
        novo_id = self.db.duplicar_projeto(projeto_id, novo_nome)
        if novo_id:
            self.db.set_config("projeto_ativo_id", str(novo_id))
            return self.load()
        return None

    def excluir_projeto(self, projeto_id: int) -> bool:
        resultado = self.db.excluir_projeto(projeto_id)
        self.load()
        return resultado
