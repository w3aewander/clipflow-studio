#!/usr/bin/env python3
"""
🎬 ClipFlow Studio - Ponto de Entrada do Aplicativo e Execução CLI
Permite iniciar a Interface Gráfica TCL/TK ou rodar a renderização diretamente pelo terminal.
Totalmente desacoplado e integrado com SQLite3 para parametrização dinâmica.
"""

import os
import sys
from pathlib import Path

# Auto-detecta e ativa .venv local se existir
_base_dir = Path(__file__).resolve().parent
_venv_lib = _base_dir / ".venv" / "lib"
if _venv_lib.exists():
    for _p in _venv_lib.glob("python*/site-packages"):
        if str(_p) not in sys.path:
            sys.path.insert(0, str(_p))

from config_manager import ConfigManager
from video_engine import VideoEngine, verificar_ferramentas_ffmpeg
from version import (
    __app_name__,
    __version__,
    __author__,
    __author_email__,
    __author_role__,
    get_author_full_credit,
)


def main():
    if "-h" in sys.argv or "--help" in sys.argv:
        print(f"🎬 {__app_name__} v{__version__} - Gerador Inteligente de Vídeo")
        print(f"Autor: {get_author_full_credit()}")
        print("\nUso:")
        print("  python3 app.py                               # Inicia a Interface Gráfica TCL/TK")
        print("  python3 gerar_video.py                       # Inicia a Interface Gráfica (ou CLI se sem display)")
        print("  python3 gerar_video.py --cli                 # Executa renderização diretamente no terminal")
        print("  python3 gerar_video.py --cli --formato 9:16  # Força formato 9:16 (Vertical Reels/Shorts)")
        print("  python3 gerar_video.py --cli --formato 16:9 # Força formato 16:9 (Horizontal YouTube)")
        print("  python3 gerar_video.py --cli --projeto NOME  # Executa projeto específico do SQLite")
        return

    # Se não pediu --cli e houver DISPLAY, abre a interface gráfica
    if "--cli" not in sys.argv:
        if os.environ.get("DISPLAY"):
            try:
                print(f"🎬 Iniciando {__app_name__} v{__version__}...", flush=True)
                print("🖥️  Interface gráfica aberta via WSLg / X11.", flush=True)
                print("💡 Se a janela estiver atrás de outras telas, clique no ícone do Remote Desktop / ClipFlow na barra do Windows.", flush=True)
                print("ℹ️  Pressione Ctrl+C neste terminal ou feche a janela gráfica para encerrar.\n", flush=True)
                from app import VideoClubeApp
                app = VideoClubeApp()
                app.mainloop()
                return
            except Exception as e:
                print(f"[Aviso] Falha ao abrir interface gráfica: {e}. Alternando para modo terminal.")

    # Modo Terminal (CLI)
    ok_ff, erro_ff = verificar_ferramentas_ffmpeg()
    if not ok_ff:
        print(f"ERRO: {erro_ff}")
        sys.exit(1)

    cfg_mgr = ConfigManager()

    # Suporte a escolha de projeto no SQLite
    if "--projeto" in sys.argv:
        idx = sys.argv.index("--projeto")
        if idx + 1 < len(sys.argv):
            nome_p = sys.argv[idx + 1]
            p = cfg_mgr.db.obter_projeto_por_nome(nome_p)
            if p:
                cfg_mgr.selecionar_projeto(p["id"])
            else:
                print(f"[Aviso] Projeto '{nome_p}' não encontrado no SQLite. Usando ativo.")

    cfg = cfg_mgr.load()
    engine = VideoEngine()

    if "--formato" in sys.argv:
        idx = sys.argv.index("--formato")
        if idx + 1 < len(sys.argv):
            cfg["resolucao_modo"] = sys.argv[idx + 1]

    print(f"🎬 {__app_name__} v{__version__} - Execução via Terminal (CLI)")
    print(f"Autor:               {get_author_full_credit()}")
    print(f"Projeto Ativo (DB):  {cfg_mgr.projeto_nome}")
    print(f"Diretório de Clipes: {cfg.get('clipes_dir')}")
    print(f"Diretório de Saída:  {cfg.get('output_dir')}")
    print(f"Título do Vídeo:     {cfg.get('titulo_video')}")
    print(f"Formato Solicitado:  {cfg.get('resolucao_modo')}")
    print(f"Voz Selecionada:     {cfg.get('voz_selecionada')}")

    def progress_cb(pct, msg):
        print(f"[{int(pct * 100):3d}%] {msg}", flush=True)

    def log_cb(msg, level):
        if level in ("SUCCESS", "WARNING", "ERROR"):
            print(f"[{level}] {msg}", flush=True)

    try:
        out = engine.processar_video_completo(cfg, progress_cb=progress_cb, log_cb=log_cb)
        print(f"\n🎉 CONCLUÍDO COM SUCESSO! Vídeo gerado em: {out}")
    except Exception as e:
        print(f"\n❌ Erro durante o processamento: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
