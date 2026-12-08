#!/usr/bin/env python3
"""
🎬 Estúdio Vídeo Clube - Aplicação Gráfica TCL/TK
União de Clipes de Vídeo, Narração com Vozes Neurais Gratuitas,
Personalização de Tela Final e Sincronização Automática Contínua.
"""

import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk
from tkinter.scrolledtext import ScrolledText
from typing import Optional

# Auto-detecta e ativa .venv local se existir
_base_dir = Path(__file__).resolve().parent
_venv_lib = _base_dir / ".venv" / "lib"
if _venv_lib.exists():
    for _p in _venv_lib.glob("python*/site-packages"):
        if str(_p) not in sys.path:
            sys.path.insert(0, str(_p))

from PIL import Image, ImageTk

from config_manager import ConfigManager, ROTEIRO_EXEMPLO
from tts_manager import TTSManager, VoiceInfo
from video_engine import VideoEngine, verificar_ferramentas_ffmpeg, FORMATOS_DISPONIVEIS, EXTENSOES_VIDEO
from version import (
    __app_name__,
    __version__,
    __author__,
    __author_email__,
    __author_role__,
    __copyright__,
    get_author_full_credit,
    get_app_title,
)


class VideoClubeApp(tk.Tk):
    """Janela principal da aplicação TCL/TK do ClipFlow Studio."""

    def __init__(self):
        super().__init__()

        self.title(f"{__app_name__} v{__version__} - Gerador de Vídeos com Narração IA")
        self.geometry("1100x690")
        self.minsize(900, 540)

        # Configura ícone da janela se possível
        try:
            self.tk.call("wm", "iconphoto", self._w, tk.PhotoImage(data=self._obter_icone_base64()))
        except Exception:
            pass

        # Inicializa gerenciadores e engines
        self.base_dir = Path(__file__).resolve().parent
        self.config_mgr = ConfigManager(self.base_dir)
        self.tts_mgr = TTSManager()
        self.video_engine = VideoEngine()

        # Fila thread-safe de mensagens da engine para a GUI
        self.msg_queue: queue.Queue = queue.Queue()
        self.worker_thread: Optional[threading.Thread] = None
        self._debounce_timer: Optional[str] = None
        self._sync_flag_timer: Optional[str] = None
        self._carregando_config = True
        self._ultimo_video_gerado: Optional[Path] = None

        # Configura estilo visual ttk
        self._configurar_estilos()

        # Cria a interface do usuário
        self._criar_componentes()

        # Carrega dados salvos
        self._carregar_configuracoes_salvas()
        self._carregando_config = False

        # Inicia polling da fila de eventos
        self.after(50, self._processar_fila_mensagens)

        # Inicia busca assíncrona por vozes online atualizadas
        threading.Thread(target=self._atualizar_vozes_background, daemon=True).start()

        # Atualiza contagem de clipes inicial
        self._atualizar_clipes_detectados()

    def _obter_icone_base64(self) -> str:
        # Ícone minimalista padrão transparente
        return ""

    def _configurar_estilos(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except Exception:
            pass

        # Paleta de cores moderna: Slate (#0f172a, #1e293b, #334155), Emerald (#10b981), Sky (#0284c7)
        bg_main = "#f8fafc"
        card_bg = "#ffffff"
        fg_text = "#0f172a"
        accent = "#059669"
        accent_hover = "#047857"

        self.configure(bg=bg_main)

        style.configure(".", background=bg_main, foreground=fg_text, font=("DejaVu Sans", 10))
        style.configure("Card.TFrame", background=card_bg, relief="solid", borderwidth=1)
        style.configure("TNotebook", background=bg_main, tabmargins=[6, 4, 6, 0])
        style.configure(
            "TNotebook.Tab",
            background="#e2e8f0",
            foreground="#334155",
            padding=[14, 8],
            font=("DejaVu Sans", 10, "bold"),
        )
        style.map(
            "TNotebook.Tab",
            background=[("selected", card_bg), ("active", "#cbd5e1")],
            foreground=[("selected", "#0f172a"), ("active", "#0f172a")],
        )

        style.configure("Header.TLabel", font=("DejaVu Sans", 14, "bold"), foreground="#0f172a", background=card_bg)
        style.configure("SubHeader.TLabel", font=("DejaVu Sans", 9), foreground="#64748b", background=card_bg)
        style.configure("Section.TLabel", font=("DejaVu Sans", 11, "bold"), foreground="#1e293b", background=card_bg)
        style.configure("Muted.TLabel", font=("DejaVu Sans", 9), foreground="#64748b", background=card_bg)
        style.configure("CardLabel.TLabel", background=card_bg, foreground=fg_text)

        # Botão Primário Verde Esmeralda
        style.configure(
            "Primary.TButton",
            background="#059669",
            foreground="#ffffff",
            font=("DejaVu Sans", 11, "bold"),
            padding=[14, 8],
            borderwidth=0,
        )
        style.map(
            "Primary.TButton",
            background=[("active", "#047857"), ("disabled", "#94a3b8")],
            foreground=[("disabled", "#f1f5f9")],
        )

        # Botão Secundário Azul Petróleo
        style.configure(
            "Secondary.TButton",
            background="#0284c7",
            foreground="#ffffff",
            font=("DejaVu Sans", 9, "bold"),
            padding=[8, 5],
        )
        style.map("Secondary.TButton", background=[("active", "#0369a1")])

        # Botão Cancelar
        style.configure(
            "Danger.TButton",
            background="#e11d48",
            foreground="#ffffff",
            font=("DejaVu Sans", 10, "bold"),
            padding=[12, 8],
        )
        style.map("Danger.TButton", background=[("active", "#be123c")])

        # Progressbar
        style.configure(
            "Horizontal.TProgressbar",
            troughcolor="#e2e8f0",
            background="#10b981",
            thickness=20,
        )

        # Treeview Estilo
        style.configure(
            "Treeview",
            background="#ffffff",
            foreground="#0f172a",
            rowheight=26,
            fieldbackground="#ffffff",
            font=("DejaVu Sans", 9),
        )
        style.configure(
            "Treeview.Heading",
            background="#e2e8f0",
            foreground="#1e293b",
            font=("DejaVu Sans", 9, "bold"),
            padding=[6, 4],
        )
        style.map("Treeview", background=[("selected", "#0284c7")], foreground=[("selected", "#ffffff")])

    def _criar_componentes(self):
        # 1. Topo / Cabeçalho
        top_frame = tk.Frame(self, bg="#0f172a", height=68)
        top_frame.pack(side="top", fill="x")

        title_box = tk.Frame(top_frame, bg="#0f172a")
        title_box.pack(side="left", padx=18, pady=10)

        lbl_app = tk.Label(
            title_box,
            text=f"🎬 {__app_name__}  v{__version__}",
            font=("DejaVu Sans", 15, "bold"),
            fg="#ffffff",
            bg="#0f172a",
        )
        lbl_app.pack(anchor="w")

        lbl_sub = tk.Label(
            title_box,
            text=f"Por {__author__} ({__author_role__}) • Formatos 9:16 e 16:9 • Narração IA",
            font=("DejaVu Sans", 9),
            fg="#94a3b8",
            bg="#0f172a",
        )
        lbl_sub.pack(anchor="w")

        top_right_box = tk.Frame(top_frame, bg="#0f172a")
        top_right_box.pack(side="right", padx=16, pady=12)

        self.lbl_sync_indicator = tk.Label(
            top_right_box,
            text="● Sincronizado",
            font=("DejaVu Sans", 9, "bold"),
            fg="#34d399",
            bg="#0f172a",
        )
        self.lbl_sync_indicator.pack(side="right", padx=(10, 0))

        btn_sobre = tk.Button(
            top_right_box,
            text="ℹ️ Sobre o Autor & Versão",
            font=("DejaVu Sans", 9, "bold"),
            fg="#f1f5f9",
            bg="#1e293b",
            activeforeground="#ffffff",
            activebackground="#334155",
            relief="flat",
            padx=10,
            pady=4,
            cursor="hand2",
            command=self._abrir_dialogo_sobre,
        )
        btn_sobre.pack(side="right")

        self.btn_gerar_topo = tk.Button(
            top_right_box,
            text="🚀 Executar Vídeo",
            font=("DejaVu Sans", 9, "bold"),
            fg="#ffffff",
            bg="#059669",
            activeforeground="#ffffff",
            activebackground="#047857",
            relief="flat",
            padx=12,
            pady=4,
            cursor="hand2",
            command=self._acao_iniciar_geracao,
        )
        self.btn_gerar_topo.pack(side="right", padx=(0, 10))

        # 2. Barra de Gestão de Projetos SQLite
        proj_bar = tk.Frame(self, bg="#1e293b", padx=14, pady=8)
        proj_bar.pack(side="top", fill="x")

        lbl_proj = tk.Label(
            proj_bar,
            text="📁 Projeto Ativo (SQLite3):",
            font=("DejaVu Sans", 9, "bold"),
            fg="#94a3b8",
            bg="#1e293b",
        )
        lbl_proj.pack(side="left", padx=(0, 8))

        self.var_projeto_nome = tk.StringVar()
        self.cb_projetos = ttk.Combobox(
            proj_bar,
            textvariable=self.var_projeto_nome,
            state="readonly",
            width=24,
            font=("DejaVu Sans", 9),
        )
        self.cb_projetos.pack(side="left", padx=(0, 10))
        self.cb_projetos.bind("<<ComboboxSelected>>", self._ao_mudar_projeto_combobox)

        btn_novo_proj = tk.Button(
            proj_bar,
            text="➕ Novo",
            font=("DejaVu Sans", 9, "bold"),
            fg="#ffffff",
            bg="#059669",
            activebackground="#047857",
            relief="flat",
            padx=8,
            pady=2,
            cursor="hand2",
            command=self._dialogo_novo_projeto,
        )
        btn_novo_proj.pack(side="left", padx=(0, 6))

        btn_dup_proj = tk.Button(
            proj_bar,
            text="📋 Duplicar",
            font=("DejaVu Sans", 9),
            fg="#f1f5f9",
            bg="#334155",
            activebackground="#475569",
            relief="flat",
            padx=8,
            pady=2,
            cursor="hand2",
            command=self._dialogo_duplicar_projeto,
        )
        btn_dup_proj.pack(side="left", padx=(0, 6))

        btn_del_proj = tk.Button(
            proj_bar,
            text="🗑️ Excluir",
            font=("DejaVu Sans", 9),
            fg="#f87171",
            bg="#334155",
            activebackground="#475569",
            relief="flat",
            padx=8,
            pady=2,
            cursor="hand2",
            command=self._acao_excluir_projeto,
        )
        btn_del_proj.pack(side="left")

        lbl_db_info = tk.Label(
            proj_bar,
            text="💾 Base Relacional SQLite3 (clipflow.db)",
            font=("DejaVu Sans", 8),
            fg="#64748b",
            bg="#1e293b",
        )
        lbl_db_info.pack(side="right")

        # 3. Rodapé Fixo com Botão de Ação e Barra de Progresso (EMBALADO PRIMEIRO PARA NUNCA FICAR CORTADO)
        bottom_frame = tk.Frame(self, bg="#ffffff", relief="groove", borderwidth=1)
        bottom_frame.pack(side="bottom", fill="x", padx=10, pady=(0, 6))

        # Linha de Status e Progresso
        prog_row = tk.Frame(bottom_frame, bg="#ffffff")
        prog_row.pack(fill="x", padx=14, pady=(6, 4))

        self.lbl_progresso_status = tk.Label(
            prog_row,
            text="Pronto para renderizar.",
            font=("DejaVu Sans", 10, "bold"),
            fg="#1e293b",
            bg="#ffffff",
            anchor="w",
        )
        self.lbl_progresso_status.pack(side="left", fill="x", expand=True)

        self.lbl_progresso_pct = tk.Label(
            prog_row,
            text="0%",
            font=("DejaVu Sans", 10, "bold"),
            fg="#059669",
            bg="#ffffff",
        )
        self.lbl_progresso_pct.pack(side="right")

        self.progress_bar = ttk.Progressbar(
            bottom_frame,
            orient="horizontal",
            mode="determinate",
            style="Horizontal.TProgressbar",
        )
        self.progress_bar.pack(fill="x", padx=14, pady=(0, 6))

        # Linha de Botões de Ação
        btn_row = tk.Frame(bottom_frame, bg="#ffffff")
        btn_row.pack(fill="x", padx=14, pady=(0, 6))

        self.btn_abrir_pasta = ttk.Button(
            btn_row,
            text="📂 Abrir Pasta do Vídeo",
            style="Secondary.TButton",
            command=self._acao_abrir_pasta_destino,
        )
        self.btn_abrir_pasta.pack(side="left", padx=(0, 6))

        self.btn_assistir = ttk.Button(
            btn_row,
            text="▶️ Assistir Vídeo Gerado",
            style="Secondary.TButton",
            command=self._acao_assistir_video,
        )
        self.btn_assistir.pack(side="left")
        self.btn_assistir.config(state="disabled")

        self.btn_cancelar = ttk.Button(
            btn_row,
            text="⏹️ Cancelar",
            style="Danger.TButton",
            command=self._acao_cancelar,
        )
        self.btn_cancelar.pack(side="right", padx=(8, 0))
        self.btn_cancelar.config(state="disabled")

        self.btn_gerar = ttk.Button(
            btn_row,
            text="🚀 GERAR VÍDEO COMPLETO",
            style="Primary.TButton",
            command=self._acao_iniciar_geracao,
        )
        self.btn_gerar.pack(side="right")

        # Linha de Rodapé com Créditos do Autor e Versão
        footer_row = tk.Frame(bottom_frame, bg="#f8fafc", pady=4)
        footer_row.pack(fill="x")

        lbl_footer_autor = tk.Label(
            footer_row,
            text=f"{__app_name__} v{__version__}  •  Autor: {__author__} <{__author_email__}>, {__author_role__}",
            font=("DejaVu Sans", 8),
            fg="#475569",
            bg="#f8fafc",
        )
        lbl_footer_autor.pack(side="left", padx=12)

        lbl_footer_info = tk.Label(
            footer_row,
            text="Formatos: 9:16 (Reels/Shorts) & 16:9 (YouTube) • Edge Neural TTS • SQLite3",
            font=("DejaVu Sans", 8, "bold"),
            fg="#059669",
            bg="#f8fafc",
        )
        lbl_footer_info.pack(side="right", padx=12)

        # 4. Área Central com Abas (Notebook - EMBALADO POR ÚLTIMO COM EXPAND=TRUE)
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(side="top", fill="both", expand=True, padx=10, pady=(4, 4))

        # Criação das 4 Abas principais
        self.tab_clipes = ttk.Frame(self.notebook)
        self.tab_narracao = ttk.Frame(self.notebook)
        self.tab_tela_final = ttk.Frame(self.notebook)
        self.tab_logs = ttk.Frame(self.notebook)

        self.notebook.add(self.tab_clipes, text=" 🎞️ Clipes & Destino ")
        self.notebook.add(self.tab_narracao, text=" 🎙️ Narração & Vozes Gratuitas ")
        self.notebook.add(self.tab_tela_final, text=" 🎨 Tela Final & Trilha ")
        self.notebook.add(self.tab_logs, text=" 📊 Console & Progresso ")

        self._montar_aba_clipes()
        self._montar_aba_narracao()
        self._montar_aba_tela_final()
        self._montar_aba_logs()

    # ==================== ABA 1: CLIPES E DESTINO (LAYOUT 2 COLUNAS) ====================
    def _montar_aba_clipes(self):
        container = tk.Frame(self.tab_clipes, bg="#f8fafc")
        container.pack(fill="both", expand=True, padx=10, pady=10)

        container.columnconfigure(0, weight=5)
        container.columnconfigure(1, weight=5)
        container.rowconfigure(0, weight=1)

        # ================= PAINEL ESQUERDO: CLIPES DETECTADOS =================
        col_esquerda = tk.Frame(container, bg="#ffffff", padx=12, pady=12, relief="solid", borderwidth=1)
        col_esquerda.grid(row=0, column=0, sticky="nsew", padx=(0, 6))

        lbl_s1 = ttk.Label(col_esquerda, text="🎞️ 1. Clipes de Vídeo Detectados", style="Section.TLabel")
        lbl_s1.pack(anchor="w", pady=(0, 4))

        lbl_desc1 = ttk.Label(
            col_esquerda,
            text="Pasta com os clipes que serão unidos em ordem sequencial:",
            style="SubHeader.TLabel",
        )
        lbl_desc1.pack(anchor="w", pady=(0, 4))

        box_dir = tk.Frame(col_esquerda, bg="#ffffff")
        box_dir.pack(fill="x", pady=(0, 6))

        self.var_clipes_dir = tk.StringVar()
        self.var_clipes_dir.trace_add("write", lambda *_: self._ao_alterar_campo("clipes_dir", self.var_clipes_dir.get()))
        entry_clipes = ttk.Entry(box_dir, textvariable=self.var_clipes_dir, font=("DejaVu Sans", 9))
        entry_clipes.pack(side="left", fill="x", expand=True, padx=(0, 6))

        btn_browse_clipes = ttk.Button(box_dir, text="Procurar...", command=self._procurar_pasta_clipes)
        btn_browse_clipes.pack(side="right")

        # Badge e resumo dos clipes encontrados
        clip_info_box = tk.Frame(col_esquerda, bg="#f1f5f9", padx=10, pady=6, relief="groove", borderwidth=1)
        clip_info_box.pack(fill="x", pady=(0, 8))

        self.lbl_clipes_resumo = tk.Label(
            clip_info_box,
            text="Verificando clipes...",
            font=("DejaVu Sans", 9, "bold"),
            bg="#f1f5f9",
            fg="#0f172a",
            anchor="w",
        )
        self.lbl_clipes_resumo.pack(side="left", fill="x", expand=True)

        btn_refresh_clipes = ttk.Button(clip_info_box, text="🔄 Atualizar", command=self._atualizar_clipes_detectados)
        btn_refresh_clipes.pack(side="right")

        lbl_clip_list = ttk.Label(col_esquerda, text="Ordem de Unificação dos Clipes (Automática por Numeração):", style="Muted.TLabel")
        lbl_clip_list.pack(anchor="w", pady=(0, 4))

        # Treeview de Clipes (OCUPA TODO O ESPAÇO VERTICAL RESTANTE COM SCROLLBAR)
        tree_frame = tk.Frame(col_esquerda, bg="#ffffff")
        tree_frame.pack(fill="both", expand=True, pady=(0, 6))

        sb_clipes = ttk.Scrollbar(tree_frame, orient="vertical")
        self.tree_clipes = ttk.Treeview(
            tree_frame,
            columns=("num", "nome", "tamanho"),
            show="headings",
            selectmode="browse",
            yscrollcommand=sb_clipes.set,
        )
        sb_clipes.config(command=self.tree_clipes.yview)

        self.tree_clipes.heading("num", text="#")
        self.tree_clipes.heading("nome", text="Nome do Clipe")
        self.tree_clipes.heading("tamanho", text="Tamanho")

        self.tree_clipes.column("num", width=42, minwidth=35, anchor="center", stretch=False)
        self.tree_clipes.column("nome", width=220, minwidth=140, anchor="w", stretch=True)
        self.tree_clipes.column("tamanho", width=85, minwidth=70, anchor="e", stretch=False)

        self.tree_clipes.pack(side="left", fill="both", expand=True)
        sb_clipes.pack(side="right", fill="y")

        box_clip_actions = tk.Frame(col_esquerda, bg="#ffffff")
        box_clip_actions.pack(fill="x")

        btn_abrir_pasta_c = ttk.Button(
            box_clip_actions,
            text="📂 Abrir Pasta dos Clipes",
            command=self._acao_abrir_pasta_clipes,
        )
        btn_abrir_pasta_c.pack(side="left")

        # ================= PAINEL DIREITO: PARÂMETROS & EXECUÇÃO =================
        col_direita = tk.Frame(container, bg="#ffffff", padx=14, pady=12, relief="solid", borderwidth=1)
        col_direita.grid(row=0, column=1, sticky="nsew", padx=(6, 0))

        lbl_s2 = ttk.Label(col_direita, text="⚙️ 2. Configurações do Vídeo Final", style="Section.TLabel")
        lbl_s2.pack(anchor="w", pady=(0, 6))

        form_grid = tk.Frame(col_direita, bg="#ffffff")
        form_grid.pack(fill="x", pady=(0, 4))
        form_grid.columnconfigure(1, weight=1)

        # 1. Título do Vídeo
        tk.Label(form_grid, text="Título:", font=("DejaVu Sans", 9, "bold"), bg="#ffffff", fg="#1e293b").grid(row=0, column=0, sticky="w", pady=3, padx=(0, 8))
        self.var_titulo = tk.StringVar()
        self.var_titulo.trace_add("write", lambda *_: self._ao_alterar_campo("titulo_video", self.var_titulo.get()))
        entry_titulo = ttk.Entry(form_grid, textvariable=self.var_titulo, font=("DejaVu Sans", 10))
        entry_titulo.grid(row=0, column=1, sticky="ew", pady=3)

        # 2. Subtítulo
        tk.Label(form_grid, text="Subtítulo:", font=("DejaVu Sans", 9, "bold"), bg="#ffffff", fg="#1e293b").grid(row=1, column=0, sticky="w", pady=3, padx=(0, 8))
        self.var_subtitulo = tk.StringVar()
        self.var_subtitulo.trace_add("write", lambda *_: self._ao_alterar_campo("subtitulo_video", self.var_subtitulo.get()))
        entry_sub = ttk.Entry(form_grid, textvariable=self.var_subtitulo, font=("DejaVu Sans", 10))
        entry_sub.grid(row=1, column=1, sticky="ew", pady=3)

        # 3. Pasta de Saída
        tk.Label(form_grid, text="Pasta Destino:", font=("DejaVu Sans", 9, "bold"), bg="#ffffff", fg="#1e293b").grid(row=2, column=0, sticky="w", pady=3, padx=(0, 8))
        box_out = tk.Frame(form_grid, bg="#ffffff")
        box_out.grid(row=2, column=1, sticky="ew", pady=3)
        self.var_output_dir = tk.StringVar()
        self.var_output_dir.trace_add("write", lambda *_: self._ao_alterar_campo("output_dir", self.var_output_dir.get()))
        entry_dest = ttk.Entry(box_out, textvariable=self.var_output_dir, font=("DejaVu Sans", 9))
        entry_dest.pack(side="left", fill="x", expand=True, padx=(0, 6))
        btn_browse_dest = ttk.Button(box_out, text="Procurar...", command=self._procurar_pasta_destino)
        btn_browse_dest.pack(side="right")

        # 4. Nome do Arquivo
        tk.Label(form_grid, text="Nome Arquivo:", font=("DejaVu Sans", 9, "bold"), bg="#ffffff", fg="#1e293b").grid(row=3, column=0, sticky="w", pady=3, padx=(0, 8))
        self.var_nome_arquivo = tk.StringVar()
        self.var_nome_arquivo.trace_add("write", lambda *_: self._ao_alterar_campo("nome_arquivo_saida", self.var_nome_arquivo.get()))
        entry_arq = ttk.Entry(form_grid, textvariable=self.var_nome_arquivo, font=("DejaVu Sans", 10))
        entry_arq.grid(row=3, column=1, sticky="ew", pady=3)

        # 5. Formato
        tk.Label(form_grid, text="Formato / Aspect:", font=("DejaVu Sans", 9, "bold"), bg="#ffffff", fg="#1e293b").grid(row=4, column=0, sticky="w", pady=3, padx=(0, 8))
        self.var_resolucao = tk.StringVar(value=FORMATOS_DISPONIVEIS[0])
        self.var_resolucao.trace_add("write", self._ao_mudar_formato)
        cb_res = ttk.Combobox(
            form_grid,
            textvariable=self.var_resolucao,
            values=FORMATOS_DISPONIVEIS,
            state="readonly",
            font=("DejaVu Sans", 9),
        )
        cb_res.grid(row=4, column=1, sticky="ew", pady=3)

        # Descrição do Formato
        self.lbl_res_desc = tk.Label(
            col_direita,
            text="",
            font=("DejaVu Sans", 8),
            bg="#ecfdf5",
            fg="#047857",
            padx=8,
            pady=4,
            anchor="w",
            justify="left",
            relief="groove",
            borderwidth=1,
        )
        self.lbl_res_desc.pack(fill="x", pady=(2, 8))

        # Card de Execução Imediata dentro da Aba 1
        card_acao = tk.Frame(col_direita, bg="#f1f5f9", padx=10, pady=8, relief="solid", borderwidth=1)
        card_acao.pack(fill="x", pady=(2, 0))

        tk.Label(
            card_acao,
            text="⚡ Execução Direta do Projeto:",
            font=("DejaVu Sans", 9, "bold"),
            fg="#1e293b",
            bg="#f1f5f9",
        ).pack(anchor="w", pady=(0, 4))

        self.btn_gerar_tab = tk.Button(
            card_acao,
            text="🚀 GERAR VÍDEO COMPLETO",
            font=("DejaVu Sans", 11, "bold"),
            fg="#ffffff",
            bg="#059669",
            activeforeground="#ffffff",
            activebackground="#047857",
            relief="flat",
            padx=16,
            pady=7,
            cursor="hand2",
            command=self._acao_iniciar_geracao,
        )
        self.btn_gerar_tab.pack(fill="x")

    # ==================== ABA 2: NARRAÇÃO E VOZES ====================
    def _montar_aba_narracao(self):
        frame = tk.Frame(self.tab_narracao, bg="#ffffff", padx=16, pady=16)
        frame.pack(fill="both", expand=True)

        # Barra superior de escolha da voz neural
        top_ctrl = tk.Frame(frame, bg="#ffffff")
        top_ctrl.pack(fill="x", pady=(0, 10))

        # Seleção de Idioma / Filtro
        lbl_filtro = ttk.Label(top_ctrl, text="Filtro de Idioma:", style="CardLabel.TLabel")
        lbl_filtro.grid(row=0, column=0, sticky="w", padx=(0, 6))

        self.var_filtro_idioma = tk.StringVar(value="Português (Brasil e Portugal)")
        cb_filtro = ttk.Combobox(
            top_ctrl,
            textvariable=self.var_filtro_idioma,
            values=[
                "Português (Brasil e Portugal)",
                "Todas as Vozes Gratuitas",
                "Inglês (English)",
                "Espanhol (Español)",
            ],
            state="readonly",
            width=26,
        )
        cb_filtro.grid(row=0, column=1, sticky="w", padx=(0, 16))
        cb_filtro.bind("<<ComboboxSelected>>", self._filtrar_vozes_dropdown)

        # Seleção de Voz
        lbl_voz = ttk.Label(top_ctrl, text="Voz Neural Gratuita:", style="CardLabel.TLabel")
        lbl_voz.grid(row=0, column=2, sticky="w", padx=(0, 6))

        self.var_voz_label = tk.StringVar()
        self.cb_vozes = ttk.Combobox(
            top_ctrl,
            textvariable=self.var_voz_label,
            state="readonly",
            width=36,
        )
        self.cb_vozes.grid(row=0, column=3, sticky="ew", padx=(0, 16))
        self.cb_vozes.bind("<<ComboboxSelected>>", self._ao_selecionar_voz)

        # Velocidade
        lbl_vel = ttk.Label(top_ctrl, text="Velocidade:", style="CardLabel.TLabel")
        lbl_vel.grid(row=0, column=4, sticky="w", padx=(0, 6))

        self.var_velocidade = tk.StringVar(value="+4%")
        self.var_velocidade.trace_add("write", lambda *_: self._ao_alterar_campo("velocidade_voz", self.var_velocidade.get()))
        cb_vel = ttk.Combobox(
            top_ctrl,
            textvariable=self.var_velocidade,
            values=["-10%", "-5%", "+0%", "+4%", "+8%", "+12%", "+16%", "+20%"],
            state="readonly",
            width=8,
        )
        cb_vel.grid(row=0, column=5, sticky="w")

        # Botões de Teste de Voz
        btn_audio_box = tk.Frame(frame, bg="#f1f5f9", padx=10, pady=8, relief="groove", borderwidth=1)
        btn_audio_box.pack(fill="x", pady=(0, 12))

        lbl_audio_hint = tk.Label(
            btn_audio_box,
            text="💡 Experimente ouvir como a voz soa antes de renderizar o vídeo:",
            font=("DejaVu Sans", 9),
            fg="#475569",
            bg="#f1f5f9",
        )
        lbl_audio_hint.pack(side="left")

        self.btn_parar_voz = ttk.Button(
            btn_audio_box,
            text="⏹️ Parar Áudio",
            command=self._parar_audio_previa,
        )
        self.btn_parar_voz.pack(side="right", padx=(6, 0))

        self.btn_testar_voz = ttk.Button(
            btn_audio_box,
            text="▶️ Ouvir Prévia da Voz",
            style="Secondary.TButton",
            command=self._testar_audio_previa,
        )
        self.btn_testar_voz.pack(side="right")

        # Editor de Texto
        lbl_roteiro = ttk.Label(
            frame,
            text="Caixa de Edição do Roteiro de Narração (Digite ou cole seu texto aqui):",
            style="Section.TLabel",
        )
        lbl_roteiro.pack(anchor="w", pady=(0, 4))

        editor_box = tk.Frame(frame, bg="#cbd5e1", padx=1, pady=1)
        editor_box.pack(fill="both", expand=True)

        self.txt_narracao = ScrolledText(
            editor_box,
            wrap="word",
            font=("DejaVu Sans", 11),
            undo=True,
            bg="#ffffff",
            fg="#0f172a",
            padx=10,
            pady=10,
            relief="flat",
        )
        self.txt_narracao.pack(fill="both", expand=True)
        self.txt_narracao.bind("<KeyRelease>", self._ao_digitar_texto_narracao)

        # Barra de Estatísticas do Texto e Ações Rápidas
        text_footer = tk.Frame(frame, bg="#ffffff")
        text_footer.pack(fill="x", pady=(8, 0))

        self.lbl_text_stats = tk.Label(
            text_footer,
            text="Caracteres: 0 | Palavras: 0 | Duração estimada: ~0s",
            font=("DejaVu Sans", 9),
            fg="#64748b",
            bg="#ffffff",
        )
        self.lbl_text_stats.pack(side="left")

        btn_limpar = ttk.Button(
            text_footer,
            text="🗑️ Limpar",
            command=self._limpar_texto_narracao,
        )
        btn_limpar.pack(side="right", padx=(6, 0))

        btn_restaurar = ttk.Button(
            text_footer,
            text="📝 Roteiro de Exemplo",
            command=self._restaurar_texto_padrao,
        )
        btn_restaurar.pack(side="right", padx=(6, 0))

        btn_colar = ttk.Button(
            text_footer,
            text="📋 Colar da Área de Transferência",
            command=self._colar_texto_narracao,
        )
        btn_colar.pack(side="right")

    # ==================== ABA 3: TELA FINAL E MÚSICA ====================
    def _montar_aba_tela_final(self):
        frame = tk.Frame(self.tab_tela_final, bg="#ffffff", padx=16, pady=16)
        frame.pack(fill="both", expand=True)

        # Opção Ativar/Desativar Tela Final
        self.var_incluir_tela_final = tk.BooleanVar(value=True)
        self.var_incluir_tela_final.trace_add(
            "write", lambda *_: self._ao_alterar_campo("incluir_tela_final", self.var_incluir_tela_final.get())
        )

        chk_tela = ttk.Checkbutton(
            frame,
            text="Incluir tela final automática com QR Code e informações de contato",
            variable=self.var_incluir_tela_final,
        )
        chk_tela.grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 10))

        # Campos da Tela Final
        lbl_sub = ttk.Label(frame, text="Subtítulo / Chamada:", style="CardLabel.TLabel")
        lbl_sub.grid(row=1, column=0, sticky="w", pady=4)

        self.var_subtitulo = tk.StringVar()
        self.var_subtitulo.trace_add("write", lambda *_: self._ao_alterar_campo("subtitulo_video", self.var_subtitulo.get()))
        entry_sub = ttk.Entry(frame, textvariable=self.var_subtitulo, font=("DejaVu Sans", 10))
        entry_sub.grid(row=1, column=1, columnspan=2, sticky="ew", pady=4)

        lbl_qr = ttk.Label(frame, text="Link do QR Code:", style="CardLabel.TLabel")
        lbl_qr.grid(row=2, column=0, sticky="w", pady=4)

        self.var_qr_link = tk.StringVar()
        self.var_qr_link.trace_add("write", lambda *_: self._ao_alterar_campo("qr_link", self.var_qr_link.get()))
        entry_qr = ttk.Entry(frame, textvariable=self.var_qr_link, font=("DejaVu Sans", 10))
        entry_qr.grid(row=2, column=1, columnspan=2, sticky="ew", pady=4)

        lbl_rep = ttk.Label(frame, text="Representantes / Nomes:", style="CardLabel.TLabel")
        lbl_rep.grid(row=3, column=0, sticky="w", pady=4)

        self.var_rep = tk.StringVar()
        self.var_rep.trace_add("write", lambda *_: self._ao_alterar_campo("contato_representantes", self.var_rep.get()))
        entry_rep = ttk.Entry(frame, textvariable=self.var_rep, font=("DejaVu Sans", 10))
        entry_rep.grid(row=3, column=1, columnspan=2, sticky="ew", pady=4)

        lbl_zap = ttk.Label(frame, text="WhatsApp / Contato:", style="CardLabel.TLabel")
        lbl_zap.grid(row=4, column=0, sticky="w", pady=4)

        self.var_zap = tk.StringVar()
        self.var_zap.trace_add("write", lambda *_: self._ao_alterar_campo("contato_whatsapp", self.var_zap.get()))
        entry_zap = ttk.Entry(frame, textvariable=self.var_zap, font=("DejaVu Sans", 10))
        entry_zap.grid(row=4, column=1, columnspan=2, sticky="ew", pady=4)

        lbl_email = ttk.Label(frame, text="E-mail de Contato:", style="CardLabel.TLabel")
        lbl_email.grid(row=5, column=0, sticky="w", pady=4)

        self.var_email = tk.StringVar()
        self.var_email.trace_add("write", lambda *_: self._ao_alterar_campo("contato_email", self.var_email.get()))
        entry_email = ttk.Entry(frame, textvariable=self.var_email, font=("DejaVu Sans", 10))
        entry_email.grid(row=5, column=1, columnspan=2, sticky="ew", pady=4)

        lbl_site = ttk.Label(frame, text="Endereço do Portal / Site:", style="CardLabel.TLabel")
        lbl_site.grid(row=6, column=0, sticky="w", pady=4)

        self.var_site = tk.StringVar()
        self.var_site.trace_add("write", lambda *_: self._ao_alterar_campo("contato_site", self.var_site.get()))
        entry_site = ttk.Entry(frame, textvariable=self.var_site, font=("DejaVu Sans", 10))
        entry_site.grid(row=6, column=1, columnspan=2, sticky="ew", pady=4)

        # Botão de Prévia da Tela Final
        btn_previa_tela = ttk.Button(
            frame,
            text="👁️ Pré-visualizar Imagem da Tela Final",
            style="Secondary.TButton",
            command=self._acao_previa_tela_final,
        )
        btn_previa_tela.grid(row=7, column=1, sticky="w", pady=(8, 16))

        # Divisor
        div = tk.Frame(frame, height=1, bg="#e2e8f0")
        div.grid(row=8, column=0, columnspan=3, sticky="ew", pady=(8, 14))

        # Seção Música de Fundo
        lbl_mus = ttk.Label(frame, text="Trilha Sonora de Fundo (Opcional):", style="Section.TLabel")
        lbl_mus.grid(row=9, column=0, columnspan=3, sticky="w", pady=(0, 4))

        lbl_mus_path = ttk.Label(frame, text="Arquivo de Áudio (.mp3):", style="CardLabel.TLabel")
        lbl_mus_path.grid(row=10, column=0, sticky="w", pady=4)

        self.var_musica_path = tk.StringVar()
        self.var_musica_path.trace_add("write", lambda *_: self._ao_alterar_campo("musica_fundo_path", self.var_musica_path.get()))
        entry_mus = ttk.Entry(frame, textvariable=self.var_musica_path, font=("DejaVu Sans", 10))
        entry_mus.grid(row=10, column=1, sticky="ew", padx=(0, 8), pady=4)

        btn_browse_mus = ttk.Button(
            frame,
            text="Escolher Música...",
            command=self._procurar_musica_fundo,
        )
        btn_browse_mus.grid(row=10, column=2, sticky="e", pady=4)

        lbl_vol = ttk.Label(frame, text="Volume da Trilha (%):", style="CardLabel.TLabel")
        lbl_vol.grid(row=11, column=0, sticky="w", pady=4)

        vol_box = tk.Frame(frame, bg="#ffffff")
        vol_box.grid(row=11, column=1, columnspan=2, sticky="w", pady=4)

        self.var_volume_musica = tk.IntVar(value=12)
        self.var_volume_musica.trace_add("write", lambda *_: self._ao_alterar_campo("volume_musica", self.var_volume_musica.get()))

        scale_vol = ttk.Scale(
            vol_box,
            from_=0,
            to=50,
            variable=self.var_volume_musica,
            orient="horizontal",
            length=220,
        )
        scale_vol.pack(side="left", padx=(0, 10))

        self.lbl_vol_val = tk.Label(vol_box, text="12%", font=("DejaVu Sans", 9, "bold"), bg="#ffffff", fg="#059669")
        self.lbl_vol_val.pack(side="left")
        scale_vol.config(command=lambda v: self.lbl_vol_val.config(text=f"{int(float(v))}%"))

        frame.columnconfigure(1, weight=1)

    # ==================== ABA 4: LOGS E CONSOLE ====================
    def _montar_aba_logs(self):
        frame = tk.Frame(self.tab_logs, bg="#ffffff", padx=16, pady=16)
        frame.pack(fill="both", expand=True)

        lbl_console = ttk.Label(frame, text="Registro Detalhado de Execução:", style="Section.TLabel")
        lbl_console.pack(anchor="w", pady=(0, 6))

        self.txt_logs = ScrolledText(
            frame,
            wrap="word",
            font=("DejaVu Sans Mono", 9),
            bg="#0f172a",
            fg="#f8fafc",
            relief="flat",
        )
        self.txt_logs.pack(fill="both", expand=True)

        # Tags de coloração de log
        self.txt_logs.tag_config("INFO", foreground="#94a3b8")
        self.txt_logs.tag_config("SUCCESS", foreground="#34d399", font=("DejaVu Sans Mono", 9, "bold"))
        self.txt_logs.tag_config("WARNING", foreground="#facc15")
        self.txt_logs.tag_config("ERROR", foreground="#f87171", font=("DejaVu Sans Mono", 9, "bold"))

        btn_clear_log = ttk.Button(
            frame,
            text="Limpar Registros",
            command=lambda: self.txt_logs.delete("1.0", "end"),
        )
        btn_clear_log.pack(anchor="e", pady=(8, 0))

    def _ao_mudar_formato(self, *args):
        val = self.var_resolucao.get()
        self._ao_alterar_campo("resolucao_modo", val)
        if "9:16" in val or "Vertical" in val:
            self.lbl_res_desc.config(
                text="📱 Formato 9:16 Vertical Ativado:\n"
                     "• Resolução: 1080x1920 (Full HD Vertical / Reels, TikTok e Shorts)\n"
                     "• Enquadramento sem distorções com barras ardósia elegantes (#0f172a)\n"
                     "• Tela final adaptativa formatada verticalmente para smartphones.",
                fg="#047857",
                bg="#ecfdf5",
            )
        elif "16:9" in val or "Horizontal" in val:
            self.lbl_res_desc.config(
                text="🖥️ Formato 16:9 Horizontal Ativado:\n"
                     "• Resolução: 1920x1080 (Full HD Widescreen / YouTube e TV)\n"
                     "• Enquadramento horizontal widescreen clássico com tela final lado-a-lado.",
                fg="#0369a1",
                bg="#f0f9ff",
            )
        else:
            self.lbl_res_desc.config(
                text="🔍 Modo Automático Ativado:\n"
                     "• O aplicativo examina as dimensões do primeiro clipe e seleciona\n"
                     "  automaticamente entre 9:16 (se vertical) ou 16:9 (se horizontal).",
                fg="#475569",
                bg="#f8fafc",
            )

    def _abrir_dialogo_sobre(self):
        win = tk.Toplevel(self)
        win.title(f"Sobre o {__app_name__}")
        win.geometry("560x430")
        win.resizable(False, False)
        win.configure(bg="#0f172a")
        win.transient(self)
        win.grab_set()

        try:
            x = self.winfo_x() + (self.winfo_width() - 560) // 2
            y = self.winfo_y() + (self.winfo_height() - 430) // 2
            win.geometry(f"+{x}+{y}")
        except Exception:
            pass

        content = tk.Frame(win, bg="#0f172a", padx=24, pady=20)
        content.pack(fill="both", expand=True)

        lbl_t = tk.Label(
            content,
            text=f"🎬 {__app_name__}",
            font=("DejaVu Sans", 18, "bold"),
            fg="#ffffff",
            bg="#0f172a",
        )
        lbl_t.pack(anchor="w")

        lbl_v = tk.Label(
            content,
            text=f"Versão {__version__} • Build Estável",
            font=("DejaVu Sans", 10, "bold"),
            fg="#10b981",
            bg="#0f172a",
        )
        lbl_v.pack(anchor="w", pady=(2, 12))

        # Card de Autoria
        card_autor = tk.Frame(content, bg="#1e293b", padx=16, pady=12, relief="flat")
        card_autor.pack(fill="x", pady=(0, 12))

        tk.Label(
            card_autor,
            text="Autor & Arquiteto de Software:",
            font=("DejaVu Sans", 9),
            fg="#94a3b8",
            bg="#1e293b",
        ).pack(anchor="w")

        tk.Label(
            card_autor,
            text=__author__,
            font=("DejaVu Sans", 12, "bold"),
            fg="#ffffff",
            bg="#1e293b",
        ).pack(anchor="w", pady=(2, 2))

        tk.Label(
            card_autor,
            text=f"{__author_role__}  •  {__author_email__}",
            font=("DejaVu Sans", 9),
            fg="#38bdf8",
            bg="#1e293b",
        ).pack(anchor="w")

        desc_txt = (
            "Destaques da Plataforma:\n"
            "• Suporte dedicado aos formatos 9:16 (Vertical) e 16:9 (Horizontal)\n"
            "• Narração neural gratuita em alta fidelidade com Microsoft Edge TTS\n"
            "• Unificação inteligente e ordenação natural dos clipes de vídeo\n"
            "• Geração de tela final adaptativa com QR Code e contatos\n"
            "• Persistência em tempo real e sincronização automática contínua"
        )
        lbl_desc = tk.Label(
            content,
            text=desc_txt,
            font=("DejaVu Sans", 9),
            fg="#cbd5e1",
            bg="#0f172a",
            justify="left",
            pady=6,
        )
        lbl_desc.pack(anchor="w")

        btn_fechar = tk.Button(
            content,
            text="Fechar",
            font=("DejaVu Sans", 10, "bold"),
            fg="#ffffff",
            bg="#059669",
            activebackground="#047857",
            relief="flat",
            padx=20,
            pady=6,
            cursor="hand2",
            command=win.destroy,
        )
        btn_fechar.pack(side="bottom", anchor="e", pady=(10, 0))

    # ==================== CARREGAMENTO E SINCRONIZAÇÃO ====================
    def _atualizar_lista_projetos_combobox(self):
        projetos = self.config_mgr.listar_projetos()
        self._mapa_projetos_por_nome = {p["nome"]: p["id"] for p in projetos}
        nomes = [p["nome"] for p in projetos]
        self.cb_projetos["values"] = nomes
        self.var_projeto_nome.set(self.config_mgr.projeto_nome)

    def _ao_mudar_projeto_combobox(self, event=None):
        nome_escolhido = self.var_projeto_nome.get()
        proj_id = self._mapa_projetos_por_nome.get(nome_escolhido)
        if proj_id and proj_id != self.config_mgr.projeto_id:
            self.config_mgr.selecionar_projeto(proj_id)
            self._carregar_configuracoes_salvas()
            self._atualizar_clipes_detectados()

    def _dialogo_novo_projeto(self):
        nome = simpledialog.askstring("Novo Projeto", "Digite o nome para o novo projeto:", parent=self)
        if nome and nome.strip():
            nome_limpo = nome.strip()
            self.config_mgr.criar_novo_projeto(nome_limpo)
            self._atualizar_lista_projetos_combobox()
            self._carregar_configuracoes_salvas()
            self._atualizar_clipes_detectados()
            messagebox.showinfo("Projeto Criado", f"Projeto '{nome_limpo}' criado com sucesso no SQLite3!")

    def _dialogo_duplicar_projeto(self):
        nome_atual = self.config_mgr.projeto_nome
        novo_nome = simpledialog.askstring(
            "Duplicar Projeto",
            f"Nome para a cópia do projeto '{nome_atual}':",
            initialvalue=f"{nome_atual} (Cópia)",
            parent=self,
        )
        if novo_nome and novo_nome.strip():
            novo_limpo = novo_nome.strip()
            res = self.config_mgr.duplicar_projeto(self.config_mgr.projeto_id, novo_limpo)
            if res:
                self._atualizar_lista_projetos_combobox()
                self._carregar_configuracoes_salvas()
                self._atualizar_clipes_detectados()
                messagebox.showinfo("Projeto Duplicado", f"Cópia '{novo_limpo}' criada com sucesso!")

    def _acao_excluir_projeto(self):
        projetos = self.config_mgr.listar_projetos()
        if len(projetos) <= 1:
            messagebox.showwarning(
                "Aviso",
                "Você possui apenas um projeto. Crie outro antes de excluir este.",
                parent=self,
            )
            return

        nome_atual = self.config_mgr.projeto_nome
        if messagebox.askyesno(
            "Excluir Projeto",
            f"Deseja realmente excluir o projeto '{nome_atual}' do banco SQLite3?\nEsta ação não poderá ser desfeita.",
            parent=self,
        ):
            self.config_mgr.excluir_projeto(self.config_mgr.projeto_id)
            self._atualizar_lista_projetos_combobox()
            self._carregar_configuracoes_salvas()
            self._atualizar_clipes_detectados()
            messagebox.showinfo("Projeto Excluído", f"Projeto '{nome_atual}' foi removido do banco SQLite3.")

    def _carregar_configuracoes_salvas(self):
        self._carregando_config = True
        cfg = self.config_mgr.load()

        self._atualizar_lista_projetos_combobox()

        self.var_clipes_dir.set(cfg.get("clipes_dir", str(self.base_dir / "clipes")))
        self.var_output_dir.set(cfg.get("output_dir", str(self.base_dir)))
        self.var_nome_arquivo.set(cfg.get("nome_arquivo_saida", "video_final.mp4"))
        self.var_titulo.set(cfg.get("titulo_video", ""))
        self.var_subtitulo.set(cfg.get("subtitulo_video", ""))

        salvo_res = cfg.get("resolucao_modo", FORMATOS_DISPONIVEIS[0])
        match_res = next(
            (
                f
                for f in FORMATOS_DISPONIVEIS
                if salvo_res in f
                or f in salvo_res
                or ("9:16" in salvo_res and "9:16" in f)
                or ("16:9" in salvo_res and "16:9" in f)
            ),
            FORMATOS_DISPONIVEIS[0],
        )
        self.var_resolucao.set(match_res)
        self._ao_mudar_formato()

        self.var_qr_link.set(cfg.get("qr_link", ""))
        self.var_rep.set(cfg.get("contato_representantes", ""))
        self.var_zap.set(cfg.get("contato_whatsapp", ""))
        self.var_email.set(cfg.get("contato_email", ""))
        self.var_site.set(cfg.get("contato_site", ""))
        self.var_incluir_tela_final.set(bool(cfg.get("incluir_tela_final", True)))

        self.var_musica_path.set(cfg.get("musica_fundo_path", ""))
        self.var_volume_musica.set(int(cfg.get("volume_musica", 12)))
        self.lbl_vol_val.config(text=f"{self.var_volume_musica.get()}%")

        self.var_velocidade.set(cfg.get("velocidade_voz", "+0%"))

        # Texto da narração
        texto = cfg.get("texto_narracao", "")
        self.txt_narracao.delete("1.0", "end")
        self.txt_narracao.insert("1.0", texto)
        self._atualizar_estatisticas_texto()

        # Configuração do Dropdown de vozes
        self._popular_dropdown_vozes()
        self._carregando_config = False

    def _ao_alterar_campo(self, chave: str, valor: any):
        if self._carregando_config:
            return
        self.config_mgr.set(chave, valor, auto_save=True)
        self._notificar_sincronizacao()

        if chave == "clipes_dir":
            self._agendar_atualizacao_clipes()

    def _ao_digitar_texto_narracao(self, event=None):
        self._atualizar_estatisticas_texto()
        # Debounce para salvar texto sem travar digitação rápida
        if self._debounce_timer:
            self.after_cancel(self._debounce_timer)
        self._debounce_timer = self.after(400, self._salvar_texto_narracao_debounced)

    def _salvar_texto_narracao_debounced(self):
        texto = self.txt_narracao.get("1.0", "end-1c")
        self.config_mgr.set("texto_narracao", texto, auto_save=True)
        self._notificar_sincronizacao()

    def _notificar_sincronizacao(self):
        self.lbl_sync_indicator.config(text="● Salvando...", fg="#fbbf24")
        if self._sync_flag_timer:
            self.after_cancel(self._sync_flag_timer)
        self._sync_flag_timer = self.after(
            500,
            lambda: self.lbl_sync_indicator.config(text="● Sincronizado", fg="#34d399"),
        )

    def _atualizar_estatisticas_texto(self):
        texto = self.txt_narracao.get("1.0", "end-1c").strip()
        caracteres = len(texto)
        palavras = len(texto.split()) if texto else 0
        # Média de fala: ~130 palavras por minuto (2.16 palavras/seg)
        duracao_estimada = int(palavras / 2.16) if palavras else 0
        minutos = duracao_estimada // 60
        segundos = duracao_estimada % 60
        tempo_str = f"{minutos}m {segundos}s" if minutos > 0 else f"{segundos}s"

        self.lbl_text_stats.config(
            text=f"Caracteres: {caracteres} | Palavras: {palavras} | Duração estimada da fala: ~{tempo_str}"
        )

    # ==================== VOZES E ÁUDIO ====================
    def _atualizar_vozes_background(self):
        try:
            self.tts_mgr.carregar_vozes_sincrono()
            self.after(0, self._popular_dropdown_vozes)
        except Exception:
            pass

    def _popular_dropdown_vozes(self):
        todas = self.tts_mgr.get_cached_voices()
        filtro = self.var_filtro_idioma.get()

        if "Português" in filtro:
            filtradas = [v for v in todas if v.locale.lower().startswith("pt")]
        elif "Inglês" in filtro:
            filtradas = [v for v in todas if v.locale.lower().startswith("en")]
        elif "Espanhol" in filtro:
            filtradas = [v for v in todas if v.locale.lower().startswith("es")]
        else:
            filtradas = todas

        if not filtradas:
            filtradas = todas

        labels = [v.display_label for v in filtradas]
        self._mapa_label_para_short = {v.display_label: v.short_name for v in filtradas}
        self._mapa_short_para_label = {v.short_name: v.display_label for v in filtradas}

        self.cb_vozes["values"] = labels

        voz_salva = self.config_mgr.get("voz_selecionada", "pt-BR-AntonioNeural")
        label_atual = self._mapa_short_para_label.get(voz_salva)

        if label_atual:
            self.var_voz_label.set(label_atual)
        elif labels:
            self.var_voz_label.set(labels[0])
            self.config_mgr.set("voz_selecionada", self._mapa_label_para_short[labels[0]])

    def _filtrar_vozes_dropdown(self, event=None):
        self._popular_dropdown_vozes()

    def _ao_selecionar_voz(self, event=None):
        lbl = self.var_voz_label.get()
        short = self._mapa_label_para_short.get(lbl)
        if short:
            self.config_mgr.set("voz_selecionada", short, auto_save=True)
            self._notificar_sincronizacao()

    def _testar_audio_previa(self):
        lbl = self.var_voz_label.get()
        voz_short = self._mapa_label_para_short.get(lbl, "pt-BR-AntonioNeural")
        velocidade = self.var_velocidade.get()
        texto = self.txt_narracao.get("1.0", "end-1c")

        self.btn_testar_voz.config(state="disabled", text="⏳ Gerando...")

        def _tarefa():
            def on_retry_log(msg):
                self.msg_queue.put(("LOG", (msg, "WARNING")))

            try:
                self.tts_mgr.testar_previa_voz(
                    voz=voz_short,
                    texto_amostra=texto,
                    velocidade=velocidade,
                    log_callback=on_retry_log,
                )
                self.msg_queue.put(("LOG", ("Reproduzindo amostra da voz...", "SUCCESS")))
            except Exception as e:
                self.msg_queue.put(("LOG", (f"Erro ao testar voz: {e}", "ERROR")))
                self.msg_queue.put(("MSG_ERROR", f"Falha ao gerar prévia de voz:\n{e}"))
            finally:
                self.msg_queue.put(("UI_VOICE_BTN_RESTORE", None))

        threading.Thread(target=_tarefa, daemon=True).start()

    def _parar_audio_previa(self):
        self.tts_mgr.parar_reproducao()

    # ==================== CLIPES E DIRETÓRIOS ====================
    def _procurar_pasta_clipes(self):
        atual = self.var_clipes_dir.get()
        escolhida = filedialog.askdirectory(
            initialdir=atual if Path(atual).exists() else str(self.base_dir),
            title="Selecione o diretório onde estão os clipes de vídeo",
        )
        if escolhida:
            self.var_clipes_dir.set(escolhida)
            self._atualizar_clipes_detectados()

    def _procurar_pasta_destino(self):
        atual = self.var_output_dir.get()
        escolhida = filedialog.askdirectory(
            initialdir=atual if Path(atual).exists() else str(self.base_dir),
            title="Selecione o diretório onde o vídeo final será salvo",
        )
        if escolhida:
            self.var_output_dir.set(escolhida)

    def _procurar_musica_fundo(self):
        arquivo = filedialog.askopenfilename(
            title="Selecione um arquivo de música de fundo",
            filetypes=[("Arquivos de Áudio", "*.mp3 *.wav *.aac *.m4a *.ogg"), ("Todos os arquivos", "*.*")],
        )
        if arquivo:
            self.var_musica_path.set(arquivo)

    def _agendar_atualizacao_clipes(self):
        self.after(300, self._atualizar_clipes_detectados)

    def _acao_abrir_pasta_clipes(self):
        pasta = Path(self.var_clipes_dir.get().strip()).resolve()
        if not pasta.exists():
            pasta.mkdir(parents=True, exist_ok=True)
        try:
            if sys.platform == "win32":
                os.startfile(str(pasta))
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(pasta)])
            else:
                subprocess.Popen(["xdg-open", str(pasta)])
        except Exception as e:
            messagebox.showinfo("Pasta de Clipes", f"Caminho:\n{pasta}")

    def _atualizar_clipes_detectados(self):
        pasta = Path(self.var_clipes_dir.get().strip())
        for item in self.tree_clipes.get_children():
            self.tree_clipes.delete(item)

        if not pasta.exists():
            self.lbl_clipes_resumo.config(
                text="❌ Diretório não existe. Selecione uma pasta válida.",
                fg="#e11d48",
            )
            return

        if not pasta.is_dir():
            self.lbl_clipes_resumo.config(
                text="❌ O caminho selecionado não é uma pasta.",
                fg="#e11d48",
            )
            return

        zerados = [
            f for f in pasta.iterdir()
            if f.is_file() and f.suffix.lower() in EXTENSOES_VIDEO and f.stat().st_size == 0
        ]
        clipes = self.video_engine.listar_clipes(pasta)
        if not clipes:
            if zerados:
                self.lbl_clipes_resumo.config(
                    text=f"⚠️ {len(zerados)} arquivo(s) com 0 bytes encontrado(s). O arquivo está vazio e não pôde ser lido.",
                    fg="#e11d48",
                )
                for f_zero in zerados:
                    self.tree_clipes.insert("", "end", values=("⚠️", f_zero.name, "0.0 MB (Arquivo Vazio)"))
            else:
                self.lbl_clipes_resumo.config(
                    text="⚠️ Nenhum vídeo (.mp4, .mov, etc.) encontrado na pasta.",
                    fg="#d97706",
                )
                self.tree_clipes.insert("", "end", values=("-", "Nenhum clipe .mp4 encontrado nesta pasta", "-"))
            return

        tamanho_total = sum(c.stat().st_size for c in clipes) / (1024 * 1024)
        msg_resumo = f"✓ {len(clipes)} clipe(s) válido(s) (Total: {tamanho_total:.1f} MB)"
        if zerados:
            msg_resumo += f" — ⚠️ {len(zerados)} arquivo(s) vazio(s) ignorado(s)"
        self.lbl_clipes_resumo.config(
            text=msg_resumo,
            fg="#059669" if not zerados else "#d97706",
        )

        for i, c in enumerate(clipes, 1):
            t_mb = c.stat().st_size / (1024 * 1024)
            self.tree_clipes.insert("", "end", values=(f"{i:02d}", c.name, f"{t_mb:.1f} MB"))

        for f_zero in zerados:
            self.tree_clipes.insert("", "end", values=("⚠️", f_zero.name, "0.0 MB (Vazio)"))

    # ==================== EDIÇÃO DE TEXTO AUXILIAR ====================
    def _limpar_texto_narracao(self):
        if messagebox.askyesno("Limpar Texto", "Deseja realmente limpar toda a caixa de texto da narração?"):
            self.txt_narracao.delete("1.0", "end")
            self._ao_digitar_texto_narracao()

    def _restaurar_texto_padrao(self):
        if messagebox.askyesno("Inserir Roteiro Exemplo", "Deseja preencher a caixa com um roteiro modelo de exemplo?"):
            self.txt_narracao.delete("1.0", "end")
            self.txt_narracao.insert("1.0", ROTEIRO_EXEMPLO)
            self._ao_digitar_texto_narracao()

    def _colar_texto_narracao(self):
        try:
            conteudo = self.clipboard_get()
            self.txt_narracao.insert("insert", conteudo)
            self._ao_digitar_texto_narracao()
        except Exception:
            pass

    # ==================== PRÉVIA DA TELA FINAL ====================
    def _acao_previa_tela_final(self):
        cfg = self.config_mgr.data
        titulo = self.var_titulo.get()
        subtitulo = self.var_subtitulo.get()
        qr_link = self.var_qr_link.get()

        contatos = [
            ("Representantes / Parceiros:", "#94a3b8", "peq"),
            (self.var_rep.get(), "#ffffff", "sub"),
            (f"WhatsApp: {self.var_zap.get()}", "#34d399", "sub"),
            (f"E-mail: {self.var_email.get()}", "#e2e8f0", "texto"),
            (f"Portal: {self.var_site.get()}", "#93c5fd", "texto"),
        ]

        from video_engine import determinar_resolucao, gerar_imagem_tela_final

        # Resolução real e formato selecionado
        largura, altura, rotulo_formato = determinar_resolucao(self.var_resolucao.get(), 1920, 1080)

        temp_png = Path("/tmp/previa_tela_final.png")
        gerar_imagem_tela_final(
            caminho_png=temp_png,
            largura=largura,
            altura=altura,
            titulo=titulo,
            subtitulo=subtitulo,
            qr_link=qr_link,
            contatos=contatos,
        )

        # Exibe janela popup com a imagem redimensionada
        win = tk.Toplevel(self)
        win.title(f"Prévia da Tela Final - {rotulo_formato}")
        win.configure(bg="#0f172a")

        pil_img = Image.open(temp_png)
        if altura > largura:  # 9:16 Vertical
            win.geometry("450x720")
            pil_img.thumbnail((400, 660))
        else:  # 16:9 Horizontal
            win.geometry("820x520")
            pil_img.thumbnail((780, 460))

        img_tk = ImageTk.PhotoImage(pil_img)

        lbl = tk.Label(win, image=img_tk, bg="#0f172a")
        lbl.image = img_tk  # Previne garbage collection
        lbl.pack(padx=16, pady=16)

    # ==================== EXECUÇÃO E PROCESSAMENTO ====================
    def _definir_estado_botoes_execucao(self, executando: bool):
        st_gerar = "disabled" if executando else "normal"
        st_cancelar = "normal" if executando else "disabled"
        txt_gerar = "⏳ Renderizando..." if executando else "🚀 GERAR VÍDEO COMPLETO"
        txt_topo = "⏳ Renderizando..." if executando else "🚀 Executar Vídeo"

        if hasattr(self, "btn_gerar"):
            self.btn_gerar.config(state=st_gerar, text=txt_gerar)
        if hasattr(self, "btn_gerar_tab"):
            self.btn_gerar_tab.config(state=st_gerar, text=txt_gerar)
        if hasattr(self, "btn_gerar_topo"):
            self.btn_gerar_topo.config(state=st_gerar, text=txt_topo)

        if hasattr(self, "btn_cancelar"):
            self.btn_cancelar.config(state=st_cancelar, text="⏹️ Cancelar")

    def _acao_iniciar_geracao(self):
        if self.video_engine.is_running:
            return

        # Garante salvamento prévio
        self.config_mgr.save()
        cfg = dict(self.config_mgr.data)

        pasta_clipes = Path(cfg.get("clipes_dir", ""))
        clipes = self.video_engine.listar_clipes(pasta_clipes)
        if not clipes:
            messagebox.showerror(
                "Nenhum Clipe Encontrado",
                f"A pasta '{pasta_clipes}' não contém arquivos de vídeo suportados.\nPor favor selecione uma pasta com clipes.",
            )
            self.notebook.select(self.tab_clipes)
            return

        # Alterna para aba de console automaticamente
        self.notebook.select(self.tab_logs)
        self.txt_logs.delete("1.0", "end")

        self._definir_estado_botoes_execucao(executando=True)
        self.btn_assistir.config(state="disabled")
        self.progress_bar["value"] = 0
        self.lbl_progresso_pct.config(text="0%")
        self.lbl_progresso_status.config(text="Iniciando processamento...", fg="#1e293b")

        def _tarefa():
            def on_progress(p: float, msg: str):
                self.msg_queue.put(("PROGRESS", (p, msg)))

            def on_log(msg: str, level: str):
                self.msg_queue.put(("LOG", (msg, level)))

            try:
                caminho_final = self.video_engine.processar_video_completo(
                    config=cfg,
                    progress_cb=on_progress,
                    log_cb=on_log,
                )
                self.msg_queue.put(("COMPLETE_SUCCESS", caminho_final))
            except InterruptedError:
                self.msg_queue.put(("COMPLETE_CANCEL", None))
            except Exception as e:
                self.msg_queue.put(("COMPLETE_ERROR", str(e)))

        self.worker_thread = threading.Thread(target=_tarefa, daemon=True)
        self.worker_thread.start()

    def _acao_cancelar(self):
        if self.video_engine.is_running:
            self.btn_cancelar.config(state="disabled", text="Cancelando...")
            self.video_engine.cancelar()

    def _acao_abrir_pasta_destino(self):
        pasta = Path(self.var_output_dir.get()).resolve()
        if not pasta.exists():
            pasta.mkdir(parents=True, exist_ok=True)
        try:
            if sys.platform == "win32":
                os.startfile(str(pasta))
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(pasta)])
            else:
                subprocess.Popen(["xdg-open", str(pasta)])
        except Exception as e:
            messagebox.showinfo("Pasta de Destino", f"Caminho:\n{pasta}")

    def _acao_assistir_video(self):
        caminho = self._ultimo_video_gerado
        if not caminho or not caminho.exists():
            # Tenta pegar pelo caminho configurado
            p = Path(self.var_output_dir.get()) / self.var_nome_arquivo.get()
            if p.exists():
                caminho = p

        if not caminho or not caminho.exists():
            messagebox.showwarning("Aviso", "O arquivo do vídeo ainda não foi gerado ou não existe.")
            return

        try:
            player = None
            for p_cmd in ["mpv", "ffplay", "vlc", "xdg-open"]:
                if shutil.which(p_cmd):
                    player = p_cmd
                    break
            if player:
                subprocess.Popen([player, str(caminho)])
            else:
                messagebox.showinfo("Vídeo Concluído", f"Vídeo disponível em:\n{caminho}")
        except Exception as e:
            messagebox.showerror("Erro ao Reproduzir", f"Não foi possível abrir o player: {e}")

    # ==================== POLLING DA FILA DE MENSAGENS ====================
    def _processar_fila_mensagens(self):
        while not self.msg_queue.empty():
            try:
                tipo, dados = self.msg_queue.get_nowait()
                if tipo == "PROGRESS":
                    p, msg = dados
                    pct = int(p * 100)
                    self.progress_bar["value"] = pct
                    self.lbl_progresso_pct.config(text=f"{pct}%")
                    self.lbl_progresso_status.config(text=msg, fg="#1e293b")

                elif tipo == "LOG":
                    msg, level = dados
                    timestamp = time.strftime("%H:%M:%S")
                    linha = f"[{timestamp}] [{level}] {msg}\n"
                    self.txt_logs.insert("end", linha, level)
                    self.txt_logs.see("end")

                elif tipo == "UI_VOICE_BTN_RESTORE":
                    self.btn_testar_voz.config(state="normal", text="▶️ Ouvir Prévia da Voz")

                elif tipo == "MSG_ERROR":
                    messagebox.showerror("Erro", dados)

                elif tipo == "COMPLETE_SUCCESS":
                    caminho = dados
                    self._ultimo_video_gerado = caminho
                    self._definir_estado_botoes_execucao(executando=False)
                    self.btn_assistir.config(state="normal")
                    self.progress_bar["value"] = 100
                    self.lbl_progresso_pct.config(text="100%")
                    self.lbl_progresso_status.config(
                        text=f"✓ Vídeo final gerado com sucesso!",
                        fg="#059669",
                    )
                    messagebox.showinfo(
                        "Vídeo Gerado com Sucesso!",
                        f"O vídeo final com narração foi gerado com sucesso!\n\nSalvo em:\n{caminho}",
                    )

                elif tipo == "COMPLETE_CANCEL":
                    self._definir_estado_botoes_execucao(executando=False)
                    self.lbl_progresso_status.config(text="Processamento cancelado.", fg="#d97706")
                    messagebox.showwarning("Cancelado", "A renderização foi cancelada pelo usuário.")

                elif tipo == "COMPLETE_ERROR":
                    self._definir_estado_botoes_execucao(executando=False)
                    self.lbl_progresso_status.config(text=f"Erro na geração do vídeo.", fg="#e11d48")
                    messagebox.showerror(
                        "Falha na Geração",
                        f"Ocorreu um erro durante o processo:\n\n{dados}",
                    )

            except queue.Empty:
                break
            except Exception as e:
                print(f"[App] Erro na fila: {e}")

        self.after(50, self._processar_fila_mensagens)


def main():
    app = VideoClubeApp()
    app.mainloop()


if __name__ == "__main__":
    main()
