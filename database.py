"""
Módulo de Banco de Dados SQLite3 (Clean Architecture)
Gerencia persistência relacional, configurações parametrizadas e múltiplos projetos/templates
sem nenhum dado chumbado (hardcoded).
"""

import json
import sqlite3
import threading
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

DB_FILE_NAME = "clipflow.db"

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS config_sistema (
    chave TEXT PRIMARY KEY,
    valor TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS projetos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT UNIQUE NOT NULL,
    titulo_video TEXT NOT NULL DEFAULT '',
    subtitulo_video TEXT NOT NULL DEFAULT '',
    clipes_dir TEXT NOT NULL DEFAULT '',
    output_dir TEXT NOT NULL DEFAULT '',
    nome_arquivo_saida TEXT NOT NULL DEFAULT 'video_final.mp4',
    resolucao_modo TEXT NOT NULL DEFAULT '📱 9:16 Vertical (1080x1920) - Reels, TikTok, Shorts, Stories',
    texto_narracao TEXT NOT NULL DEFAULT '',
    voz_selecionada TEXT NOT NULL DEFAULT 'pt-BR-AntonioNeural',
    velocidade_voz TEXT NOT NULL DEFAULT '+0%',
    volume_voz TEXT NOT NULL DEFAULT '+0%',
    incluir_tela_final INTEGER NOT NULL DEFAULT 1,
    qr_link TEXT NOT NULL DEFAULT '',
    contato_representantes TEXT NOT NULL DEFAULT '',
    contato_whatsapp TEXT NOT NULL DEFAULT '',
    contato_email TEXT NOT NULL DEFAULT '',
    contato_site TEXT NOT NULL DEFAULT '',
    musica_fundo_path TEXT NOT NULL DEFAULT '',
    volume_musica INTEGER NOT NULL DEFAULT 12,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""


def obter_projeto_padrao(base_dir: Path, nome: str = "Projeto Padrão") -> Dict[str, Any]:
    """Retorna um dicionário com estrutura de projeto limpa e totalmente genérica."""
    agora = datetime.now().isoformat()
    return {
        "nome": nome,
        "titulo_video": "Meu Novo Vídeo",
        "subtitulo_video": "Subtítulo ou Chamada para Ação",
        "clipes_dir": str((base_dir / "clipes").resolve()),
        "output_dir": str(base_dir.resolve()),
        "nome_arquivo_saida": "video_final.mp4",
        "resolucao_modo": "📱 9:16 Vertical (1080x1920) - Reels, TikTok, Shorts, Stories",
        "texto_narracao": "Digite ou cole aqui o roteiro da sua narração personalizada.",
        "voz_selecionada": "pt-BR-AntonioNeural",
        "velocidade_voz": "+0%",
        "volume_voz": "+0%",
        "incluir_tela_final": 1,
        "qr_link": "https://seusite.com.br",
        "contato_representantes": "Seu Nome / Sua Empresa",
        "contato_whatsapp": "(00) 00000-0000",
        "contato_email": "contato@seusite.com.br",
        "contato_site": "www.seusite.com.br",
        "musica_fundo_path": "",
        "volume_musica": 12,
        "created_at": agora,
        "updated_at": agora,
    }


class DatabaseManager:
    """Controlador central de persistência em SQLite3 com suporte a concorrência."""

    _instance = None
    _lock = threading.RLock()

    def __init__(self, db_path: Optional[Path] = None):
        if db_path is None:
            self.base_dir = Path(__file__).resolve().parent
            self.db_path = self.base_dir / DB_FILE_NAME
        else:
            self.db_path = Path(db_path).resolve()
            self.base_dir = self.db_path.parent

        self._db_lock = threading.RLock()
        self._inicializar_banco()

    def _obter_conexao(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _inicializar_banco(self):
        with self._db_lock:
            with self._obter_conexao() as conn:
                conn.executescript(SCHEMA_SQL)
                conn.commit()

            # Se a tabela de projetos estiver vazia, cria o primeiro projeto
            self._assegurar_projeto_inicial()

    def _assegurar_projeto_inicial(self):
        projetos = self.listar_projetos()
        if not projetos:
            # Verifica se podemos migrar dados de um app_config.json legado existente
            legado_json = self.base_dir / "app_config.json"
            projeto_dados = obter_projeto_padrao(self.base_dir, "Projeto Padrão")

            if legado_json.exists():
                try:
                    with open(legado_json, "r", encoding="utf-8") as f:
                        dados = json.load(f)
                    for k in projeto_dados.keys():
                        if k in dados:
                            projeto_dados[k] = (
                                1 if dados[k] is True else (0 if dados[k] is False else dados[k])
                            )
                except Exception as e:
                    print(f"[DB] Aviso ao migrar JSON legado: {e}")

            novo_id = self.criar_projeto(projeto_dados)
            self.set_config("projeto_ativo_id", str(novo_id))

    # ==================== CONFIGURAÇÕES DO SISTEMA ====================
    def get_config(self, chave: str, default: Any = None) -> Any:
        with self._db_lock:
            with self._obter_conexao() as conn:
                cursor = conn.execute(
                    "SELECT valor FROM config_sistema WHERE chave = ?", (chave,)
                )
                row = cursor.fetchone()
                if row:
                    try:
                        return json.loads(row["valor"])
                    except Exception:
                        return row["valor"]
                return default

    def set_config(self, chave: str, valor: Any):
        agora = datetime.now().isoformat()
        valor_json = json.dumps(valor, ensure_ascii=False) if not isinstance(valor, str) else valor
        with self._db_lock:
            with self._obter_conexao() as conn:
                conn.execute(
                    """
                    INSERT INTO config_sistema (chave, valor, updated_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(chave) DO UPDATE SET valor = excluded.valor, updated_at = excluded.updated_at
                    """,
                    (chave, valor_json, agora),
                )
                conn.commit()

    # ==================== GERENCIAMENTO DE PROJETOS ====================
    def listar_projetos(self) -> List[Dict[str, Any]]:
        with self._db_lock:
            with self._obter_conexao() as conn:
                cursor = conn.execute("SELECT * FROM projetos ORDER BY updated_at DESC")
                return [dict(row) for row in cursor.fetchall()]

    def obter_projeto(self, projeto_id: int) -> Optional[Dict[str, Any]]:
        with self._db_lock:
            with self._obter_conexao() as conn:
                cursor = conn.execute("SELECT * FROM projetos WHERE id = ?", (projeto_id,))
                row = cursor.fetchone()
                if row:
                    d = dict(row)
                    d["incluir_tela_final"] = bool(d.get("incluir_tela_final", 1))
                    return d
                return None

    def obter_projeto_por_nome(self, nome: str) -> Optional[Dict[str, Any]]:
        with self._db_lock:
            with self._obter_conexao() as conn:
                cursor = conn.execute("SELECT * FROM projetos WHERE nome = ?", (nome,))
                row = cursor.fetchone()
                if row:
                    d = dict(row)
                    d["incluir_tela_final"] = bool(d.get("incluir_tela_final", 1))
                    return d
                return None

    def obter_projeto_ativo(self) -> Dict[str, Any]:
        ativo_id_str = self.get_config("projeto_ativo_id")
        if ativo_id_str:
            try:
                proj = self.obter_projeto(int(ativo_id_str))
                if proj:
                    return proj
            except Exception:
                pass

        todos = self.listar_projetos()
        if todos:
            proj = self.obter_projeto(todos[0]["id"])
            self.set_config("projeto_ativo_id", str(proj["id"]))
            return proj

        # Se nenhum projeto existir, cria um novo
        padrao = obter_projeto_padrao(self.base_dir, "Projeto 1")
        novo_id = self.criar_projeto(padrao)
        self.set_config("projeto_ativo_id", str(novo_id))
        return self.obter_projeto(novo_id)

    def criar_projeto(self, dados: Dict[str, Any]) -> int:
        agora = datetime.now().isoformat()
        campos = [
            "nome", "titulo_video", "subtitulo_video", "clipes_dir", "output_dir",
            "nome_arquivo_saida", "resolucao_modo", "texto_narracao", "voz_selecionada",
            "velocidade_voz", "volume_voz", "incluir_tela_final", "qr_link",
            "contato_representantes", "contato_whatsapp", "contato_email", "contato_site",
            "musica_fundo_path", "volume_musica", "created_at", "updated_at",
        ]
        valores = []
        for c in campos:
            if c in ("created_at", "updated_at"):
                valores.append(dados.get(c, agora))
            elif c == "incluir_tela_final":
                valores.append(1 if dados.get(c, True) else 0)
            else:
                valores.append(dados.get(c, ""))

        with self._db_lock:
            with self._obter_conexao() as conn:
                cursor = conn.execute(
                    f"INSERT INTO projetos ({', '.join(campos)}) VALUES ({', '.join(['?'] * len(campos))})",
                    valores,
                )
                conn.commit()
                return cursor.lastrowid

    def atualizar_projeto(self, projeto_id: int, dados: Dict[str, Any]) -> bool:
        agora = datetime.now().isoformat()
        campos_permitidos = [
            "nome", "titulo_video", "subtitulo_video", "clipes_dir", "output_dir",
            "nome_arquivo_saida", "resolucao_modo", "texto_narracao", "voz_selecionada",
            "velocidade_voz", "volume_voz", "incluir_tela_final", "qr_link",
            "contato_representantes", "contato_whatsapp", "contato_email", "contato_site",
            "musica_fundo_path", "volume_musica",
        ]
        sets = []
        valores = []
        for k, v in dados.items():
            if k in campos_permitidos:
                sets.append(f"{k} = ?")
                if k == "incluir_tela_final":
                    valores.append(1 if v else 0)
                else:
                    valores.append(v)

        if not sets:
            return False

        sets.append("updated_at = ?")
        valores.append(agora)
        valores.append(projeto_id)

        with self._db_lock:
            with self._obter_conexao() as conn:
                conn.execute(
                    f"UPDATE projetos SET {', '.join(sets)} WHERE id = ?",
                    valores,
                )
                conn.commit()
                return True

    def duplicar_projeto(self, projeto_id: int, novo_nome: str) -> Optional[int]:
        orig = self.obter_projeto(projeto_id)
        if not orig:
            return None
        novo = dict(orig)
        del novo["id"]
        novo["nome"] = novo_nome
        agora = datetime.now().isoformat()
        novo["created_at"] = agora
        novo["updated_at"] = agora
        novo_id = self.criar_projeto(novo)
        return novo_id

    def excluir_projeto(self, projeto_id: int) -> bool:
        with self._db_lock:
            with self._obter_conexao() as conn:
                conn.execute("DELETE FROM projetos WHERE id = ?", (projeto_id,))
                conn.commit()

        # Se excluiu o ativo, seleciona outro
        ativo = self.get_config("projeto_ativo_id")
        if ativo and str(projeto_id) == str(ativo):
            restantes = self.listar_projetos()
            if restantes:
                self.set_config("projeto_ativo_id", str(restantes[0]["id"]))
            else:
                self._assegurar_projeto_inicial()
        return True
