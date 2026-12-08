"""
Motor de Processamento de Vídeo (Video Engine)
Responsável por escanear clipes, padronizar resoluções, sintetizar narração,
gerar tela final personalizada e unir áudio/vídeo via FFmpeg de forma assíncrona.
"""

import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import qrcode
from PIL import Image, ImageDraw, ImageFont

from tts_manager import TTSManager
from version import __app_name__, __version__, __author__, __author_email__, __author_role__

EXTENSOES_VIDEO = {".mp4", ".mov", ".mkv", ".webm", ".avi"}

FORMATOS_DISPONIVEIS = [
    "📱 9:16 Vertical (1080x1920) - Reels, TikTok, Shorts, Stories",
    "🖥️ 16:9 Horizontal (1920x1080) - YouTube, Feed, TV",
    "🔍 Automático (Detectar pelo 1º clipe)",
]


def determinar_resolucao(modo: str, w_orig: int, h_orig: int) -> Tuple[int, int, str]:
    """
    Especifica a resolução de saída do vídeo com base na seleção do usuário.
    Garante suporte de primeira classe aos formatos 9:16 (Vertical) e 16:9 (Horizontal).
    """
    modo_str = str(modo).lower()
    if "9:16" in modo_str or "1080x1920" in modo_str or "vertical" in modo_str or "reels" in modo_str:
        return 1080, 1920, "📱 9:16 Vertical (1080x1920 - Reels/TikTok/Shorts)"
    elif "16:9" in modo_str or "1920x1080" in modo_str or "horizontal" in modo_str:
        return 1920, 1080, "🖥️ 16:9 Horizontal (1920x1080 - YouTube/Feed)"
    else:
        # Automático: detecta se o primeiro clipe gravado é vertical ou horizontal
        if h_orig > w_orig:
            return 1080, 1920, "📱 9:16 Vertical (1080x1920 - Detectado pelo 1º clipe)"
        else:
            return 1920, 1080, "🖥️ 16:9 Horizontal (1920x1080 - Detectado pelo 1º clipe)"


def natural_sort_key(p: Path):
    """Ordena arquivos de forma natural: Clipe (2) antes de Clipe (10)."""
    return [
        int(t) if t.isdigit() else t.lower()
        for t in re.split(r"(\d+)", p.name)
    ]


def verificar_ferramentas_ffmpeg() -> Tuple[bool, str]:
    if not shutil.which("ffmpeg"):
        return False, "FFmpeg não foi encontrado no sistema. Por favor instale o ffmpeg."
    if not shutil.which("ffprobe"):
        return False, "FFprobe não foi encontrado no sistema. Por favor instale o ffprobe."
    return True, ""


def obter_info_video(caminho: Path) -> Tuple[int, int, float]:
    """Retorna (largura, altura, duracao_em_segundos)."""
    if not caminho.exists():
        raise FileNotFoundError(f"Arquivo de vídeo não encontrado: {caminho}")
    if caminho.stat().st_size == 0:
        raise ValueError(f"O arquivo de vídeo '{caminho.name}' está vazio (0 bytes).")

    cmd = [
        "ffprobe",
        "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=width,height",
        "-show_entries", "format=duration",
        "-of", "json",
        str(caminho),
    ]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    except subprocess.CalledProcessError as e:
        erro_detalhe = e.stderr.strip() if e.stderr else "Erro desconhecido ao ler stream"
        raise RuntimeError(f"O arquivo '{caminho.name}' é inválido ou corrompido: {erro_detalhe}") from e

    dados = json.loads(res.stdout)
    streams = dados.get("streams", [])
    if not streams:
        raise ValueError(f"Nenhum stream de vídeo encontrado em {caminho.name}")
    stream = streams[0]
    duracao_raw = dados.get("format", {}).get("duration", "0")
    duracao = float(duracao_raw)
    return int(stream["width"]), int(stream["height"]), duracao


def obter_duracao_audio(caminho: Path) -> float:
    """Retorna duracao em segundos do arquivo de áudio."""
    if not caminho.exists():
        raise FileNotFoundError(f"Arquivo de áudio não encontrado: {caminho}")
    if caminho.stat().st_size == 0:
        raise ValueError(f"O arquivo de áudio '{caminho.name}' está vazio (0 bytes).")

    cmd = [
        "ffprobe",
        "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(caminho),
    ]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    except subprocess.CalledProcessError as e:
        erro_detalhe = e.stderr.strip() if e.stderr else "Erro desconhecido ao ler áudio"
        raise RuntimeError(f"Falha ao ler áudio '{caminho.name}': {erro_detalhe}") from e

    return float(res.stdout.strip())


def carregar_fonte(tamanho: int, negrito: bool = False):
    candidatos = (
        [
            "/usr/share/fonts/truetype/ubuntu/Ubuntu-B.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/lato/Lato-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        ]
        if negrito
        else [
            "/usr/share/fonts/truetype/ubuntu/Ubuntu-R.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/lato/Lato-Regular.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        ]
    )
    for fonte in candidatos:
        if os.path.exists(fonte):
            try:
                return ImageFont.truetype(fonte, tamanho)
            except Exception:
                pass
    try:
        return ImageFont.load_default(size=tamanho)
    except TypeError:
        return ImageFont.load_default()


def gerar_imagem_tela_final(
    caminho_png: Path,
    largura: int,
    altura: int,
    titulo: str = "",
    subtitulo: str = "",
    qr_link: str = "",
    contatos: Optional[List[Tuple[str, str, str]]] = None,
):
    """Gera o PNG com design sofisticado, moderno e responsivo à resolução."""
    img = Image.new("RGB", (largura, altura), "#0f172a")
    draw = ImageDraw.Draw(img)

    # Faixas decorativas de borda em esmeralda (#10b981)
    faixa_h = max(6, int(altura * 0.015))
    draw.rectangle([0, 0, largura, faixa_h], fill="#10b981")
    draw.rectangle([0, altura - faixa_h, largura, altura], fill="#10b981")

    vertical = altura > largura
    f_titulo = carregar_fonte(int(min(largura, altura) * 0.058), negrito=True)
    f_sub = carregar_fonte(int(min(largura, altura) * 0.032), negrito=True)
    f_texto = carregar_fonte(int(min(largura, altura) * 0.026), negrito=False)
    f_peq = carregar_fonte(int(min(largura, altura) * 0.022), negrito=True)

    # QR Code (gera se houver link válido)
    tem_qr = bool(qr_link and qr_link.strip())
    link_qr_final = qr_link.strip() if tem_qr else "https://github.com/w3aewander/clipflow-studio"
    qr = qrcode.QRCode(box_size=10, border=2)
    qr.add_data(link_qr_final)
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color="#0f172a", back_color="#ffffff").convert("RGB")

    qr_size = int(min(largura, altura) * (0.38 if vertical else 0.42))
    qr_img = qr_img.resize((qr_size, qr_size), Image.Resampling.NEAREST)

    if contatos is None:
        contatos = []

    fonte_map = {"peq": f_peq, "sub": f_sub, "texto": f_texto}

    if vertical:
        cx = largura // 2
        draw.text((cx, int(altura * 0.10)), titulo, fill="#ffffff", font=f_titulo, anchor="mm")
        draw.text((cx, int(altura * 0.16)), subtitulo, fill="#93c5fd", font=f_sub, anchor="mm")

        pad = 20
        qx = cx - qr_size // 2
        qy = int(altura * 0.23)
        draw.rounded_rectangle(
            [qx - pad, qy - pad, qx + qr_size + pad, qy + qr_size + pad],
            radius=24,
            fill="#ffffff",
        )
        img.paste(qr_img, (qx, qy))

        draw.text(
            (cx, qy + qr_size + 45),
            "Aponte a câmera para acessar",
            fill="#34d399",
            font=f_peq,
            anchor="mm",
        )

        y_info = qy + qr_size + 120
        espacamento = int(altura * 0.048)
        for texto, cor, tipo_f in contatos:
            f = fonte_map.get(tipo_f, f_texto)
            draw.text((cx, y_info), texto, fill=cor, font=f, anchor="mm")
            y_info += espacamento
    else:
        x_left = int(largura * 0.08)
        draw.text((x_left, int(altura * 0.15)), titulo, fill="#ffffff", font=f_titulo)
        draw.text((x_left, int(altura * 0.26)), subtitulo, fill="#93c5fd", font=f_sub)

        y_info = int(altura * 0.40)
        espacamento = int(altura * 0.08)
        for texto, cor, tipo_f in contatos:
            f = fonte_map.get(tipo_f, f_texto)
            draw.text((x_left, y_info), texto, fill=cor, font=f)
            y_info += espacamento

        pad = 20
        qx = int(largura * 0.65)
        qy = int((altura - qr_size) // 2) - 15
        draw.rounded_rectangle(
            [qx - pad, qy - pad, qx + qr_size + pad, qy + qr_size + pad + 40],
            radius=22,
            fill="#ffffff",
        )
        img.paste(qr_img, (qx, qy))
        draw.text(
            (qx + qr_size // 2, qy + qr_size + 20),
            "Acesse o Portal Oficial",
            fill="#0f172a",
            font=f_peq,
            anchor="mm",
        )

    img.save(caminho_png)


class VideoEngine:
    """Controlador de execução do processamento de vídeo com suporte a threads e cancelamento."""

    def __init__(self):
        self.tts_manager = TTSManager()
        self._current_process: Optional[subprocess.Popen] = None
        self._cancel_requested = False
        self._is_running = False
        self._lock = threading.Lock()

    @property
    def is_running(self) -> bool:
        return self._is_running

    def cancelar(self):
        """Solicita o cancelamento imediato da renderização."""
        with self._lock:
            self._cancel_requested = True
            if self._current_process:
                try:
                    self._current_process.terminate()
                    self._current_process.kill()
                except Exception:
                    pass

    def listar_clipes(self, pasta_clipes: Path) -> List[Path]:
        p = Path(pasta_clipes).resolve()
        if not p.exists() or not p.is_dir():
            return []
        clipes = [
            f for f in p.iterdir()
            if f.is_file() and f.suffix.lower() in EXTENSOES_VIDEO and f.stat().st_size > 0
        ]
        clipes.sort(key=natural_sort_key)
        return clipes

    def _executar_cmd(self, cmd: List[str], log_cb: Optional[Callable[[str, str], None]] = None):
        with self._lock:
            if self._cancel_requested:
                raise InterruptedError("Operação cancelada pelo usuário.")

        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
            universal_newlines=True,
        )
        with self._lock:
            self._current_process = proc

        _, stderr = proc.communicate()

        with self._lock:
            self._current_process = None
            if self._cancel_requested:
                raise InterruptedError("Operação cancelada pelo usuário.")

        if proc.returncode != 0:
            err_msg = stderr[-800:] if stderr else "Erro desconhecido no FFmpeg"
            if log_cb:
                log_cb(f"Falha FFmpeg: {err_msg}", "ERROR")
            raise RuntimeError(f"FFmpeg retornou código {proc.returncode}: {err_msg}")

    def processar_video_completo(
        self,
        config: Dict[str, Any],
        progress_cb: Optional[Callable[[float, str], None]] = None,
        log_cb: Optional[Callable[[str, str], None]] = None,
    ) -> Path:
        """
        Executa o pipeline completo:
        1. Validação de ferramentas e diretórios
        2. Geração da narração TTS com a voz selecionada
        3. Padronização e normalização de cada clipe
        4. Geração de tela final animada/estática com QR Code
        5. Concatenação de vídeo
        6. Mixagem de áudio (narração + música opcional)
        7. Entrega no arquivo final de saída
        """
        self._cancel_requested = False
        self._is_running = True

        def emit_log(msg: str, level: str = "INFO"):
            if log_cb:
                log_cb(msg, level)

        def emit_prog(p: float, msg: str):
            if progress_cb:
                progress_cb(p, msg)

        try:
            # 1. Validações preliminares
            emit_prog(0.02, "Verificando ferramentas do sistema...")
            emit_log("Iniciando verificação de dependências (ffmpeg, ffprobe)...")
            ok_ff, erro_ff = verificar_ferramentas_ffmpeg()
            if not ok_ff:
                raise RuntimeError(erro_ff)

            pasta_clipes = Path(config.get("clipes_dir", "")).resolve()
            output_dir = Path(config.get("output_dir", "")).resolve()
            nome_arquivo = config.get("nome_arquivo_saida", "video_final.mp4").strip()
            if not nome_arquivo.lower().endswith(".mp4"):
                nome_arquivo += ".mp4"
            arquivo_saida = output_dir / nome_arquivo

            output_dir.mkdir(parents=True, exist_ok=True)

            clipes = self.listar_clipes(pasta_clipes)
            if not clipes:
                raise FileNotFoundError(
                    f"Nenhum arquivo de vídeo encontrado na pasta: {pasta_clipes}"
                )

            emit_log(f"Encontrados {len(clipes)} clipes em {pasta_clipes}")

            # 2. Resolução do vídeo (especificação explícita 9:16 ou 16:9)
            modo_res = config.get("resolucao_modo", "Automático (Detectar pelo 1º clipe)")
            w0, h0, _ = obter_info_video(clipes[0])
            largura, altura, tipo_orientacao = determinar_resolucao(modo_res, w0, h0)

            emit_log(f"Formato selecionado: {tipo_orientacao} ({largura}x{altura})")

            with tempfile.TemporaryDirectory() as tmp_str:
                tmp = Path(tmp_str)

                # 3. Geração de Narração
                emit_prog(0.08, "Gerando narração com IA (Edge TTS)...")
                texto_narracao = config.get("texto_narracao", "").strip()
                voz = config.get("voz_selecionada", "pt-BR-AntonioNeural")
                velocidade = config.get("velocidade_voz", "+4%")
                volume = config.get("volume_voz", "+0%")

                narracao_path = tmp / "narracao.mp3"
                if texto_narracao:
                    emit_log(f"Sintetizando narração com voz: {voz} (Velocidade: {velocidade})")

                    def on_retry_narration(t, max_t, motivo):
                        emit_log(
                            f"Conexão com servidor neural oscilou. Reconectando automaticamente (Tentativa {t + 1}/{max_t})...",
                            "WARNING",
                        )

                    self.tts_manager.sintetizar(
                        texto=texto_narracao,
                        voz=voz,
                        caminho_saida=narracao_path,
                        velocidade=velocidade,
                        volume=volume,
                        retry_callback=on_retry_narration,
                    )
                    dur_narracao = obter_duracao_audio(narracao_path)
                    emit_log(f"Narração sintetizada com sucesso! Duração: {dur_narracao:.1f}s")
                else:
                    dur_narracao = 0.0
                    emit_log("Nenhum texto de narração fornecido. Vídeo continuará sem narração de voz.", "WARNING")

                # 4. Processamento e padronização dos clipes
                vf = (
                    f"scale={largura}:{altura}:force_original_aspect_ratio=decrease,"
                    f"pad={largura}:{altura}:(ow-iw)/2:(oh-ih)/2:color=#0f172a,"
                    f"setsar=1,fps=30,format=yuv420p"
                )

                segmentos: List[Path] = []
                dur_total_clipes = 0.0
                total_clipes = len(clipes)

                for idx, clipe in enumerate(clipes):
                    if self._cancel_requested:
                        raise InterruptedError("Operação cancelada.")

                    prog = 0.15 + (idx / total_clipes) * 0.55
                    msg_clipe = f"Processando clipe {idx + 1}/{total_clipes}: {clipe.name}"
                    emit_prog(prog, msg_clipe)
                    emit_log(msg_clipe)

                    seg = tmp / f"seg_{idx:03d}.mp4"
                    cmd_seg = [
                        "ffmpeg", "-y", "-i", str(clipe),
                        "-vf", vf,
                        "-an",
                        "-c:v", "libx264", "-preset", "faster", "-crf", "20",
                        str(seg),
                    ]
                    self._executar_cmd(cmd_seg, log_cb)
                    _, _, d = obter_info_video(seg)
                    dur_total_clipes += d
                    segmentos.append(seg)

                emit_log(f"Duração combinada dos clipes: {dur_total_clipes:.1f}s")

                # 5. Tela Final
                incluir_tela_final = config.get("incluir_tela_final", True)
                if incluir_tela_final:
                    emit_prog(0.72, "Criando tela final personalizada...")
                    dur_tela_final = max(5.0, (dur_narracao - dur_total_clipes) + 2.0)
                    emit_log(f"Gerando tela final com QR Code ({dur_tela_final:.1f}s)...")

                    titulo = config.get("titulo_video", "").strip()
                    subtitulo = config.get("subtitulo_video", "").strip()
                    qr_link = config.get("qr_link", "").strip()

                    contatos = []
                    rep = config.get("contato_representantes", "").strip()
                    zap = config.get("contato_whatsapp", "").strip()
                    email = config.get("contato_email", "").strip()
                    site = config.get("contato_site", "").strip()

                    if rep:
                        contatos.append(("Contato / Apresentação:", "#94a3b8", "peq"))
                        contatos.append((rep, "#ffffff", "sub"))
                    if zap:
                        contatos.append((f"WhatsApp: {zap}", "#34d399", "sub"))
                    if email:
                        contatos.append((f"E-mail: {email}", "#e2e8f0", "texto"))
                    if site:
                        contatos.append((f"Portal: {site}", "#93c5fd", "texto"))

                    tela_png = tmp / "tela_final.png"
                    gerar_imagem_tela_final(
                        caminho_png=tela_png,
                        largura=largura,
                        altura=altura,
                        titulo=titulo,
                        subtitulo=subtitulo,
                        qr_link=qr_link,
                        contatos=contatos,
                    )

                    seg_final = tmp / "seg_final.mp4"
                    cmd_tela = [
                        "ffmpeg", "-y", "-loop", "1", "-i", str(tela_png),
                        "-t", f"{dur_tela_final:.2f}",
                        "-vf", "setsar=1,fps=30,format=yuv420p",
                        "-an",
                        "-c:v", "libx264", "-preset", "faster", "-crf", "20",
                        str(seg_final),
                    ]
                    self._executar_cmd(cmd_tela, log_cb)
                    segmentos.append(seg_final)

                # 6. Concatenação dos segmentos
                emit_prog(0.80, "Unindo todos os segmentos de vídeo...")
                emit_log(f"Unindo {len(segmentos)} segmentos de vídeo via concat demuxer...")
                lista_txt = tmp / "lista.txt"
                lista_txt.write_text(
                    "\n".join([f"file '{s.name}'" for s in segmentos]),
                    encoding="utf-8",
                )

                video_mudo = tmp / "video_mudo.mp4"
                cmd_concat = [
                    "ffmpeg", "-y", "-f", "concat", "-safe", "0",
                    "-i", str(lista_txt),
                    "-c", "copy",
                    str(video_mudo),
                ]
                self._executar_cmd(cmd_concat, log_cb)

                # 7. Mixagem de Áudio Final
                emit_prog(0.88, "Mixando áudio e gerando arquivo final...")
                musica_path_str = config.get("musica_fundo_path", "").strip()
                musica_path = Path(musica_path_str).resolve() if musica_path_str else None
                tem_musica = musica_path and musica_path.exists() and musica_path.is_file()

                vol_musica_pct = float(config.get("volume_musica", 12)) / 100.0

                if texto_narracao and tem_musica:
                    emit_log(f"Mixando narração e trilha sonora ({musica_path.name}) a {vol_musica_pct:.2f} volume...")
                    cmd_final = [
                        "ffmpeg", "-y",
                        "-i", str(video_mudo),
                        "-i", str(narracao_path),
                        "-stream_loop", "-1", "-i", str(musica_path),
                        "-filter_complex",
                        f"[1:a]volume=1.0[voz];[2:a]volume={vol_musica_pct:.2f}[bg];[voz][bg]amix=inputs=2:duration=first:dropout_transition=2[aout]",
                        "-map", "0:v:0", "-map", "[aout]",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                        "-shortest", "-movflags", "+faststart",
                        str(arquivo_saida),
                    ]
                elif texto_narracao:
                    emit_log("Inserindo narração no vídeo...")
                    cmd_final = [
                        "ffmpeg", "-y",
                        "-i", str(video_mudo),
                        "-i", str(narracao_path),
                        "-map", "0:v:0", "-map", "1:a:0",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                        "-movflags", "+faststart",
                        str(arquivo_saida),
                    ]
                elif tem_musica:
                    emit_log(f"Inserindo trilha sonora ({musica_path.name})...")
                    cmd_final = [
                        "ffmpeg", "-y",
                        "-i", str(video_mudo),
                        "-stream_loop", "-1", "-i", str(musica_path),
                        "-map", "0:v:0", "-map", "1:a:0",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                        "-shortest", "-movflags", "+faststart",
                        str(arquivo_saida),
                    ]
                else:
                    emit_log("Copiando vídeo final sem faixa adicional de áudio...")
                    cmd_final = [
                        "ffmpeg", "-y",
                        "-i", str(video_mudo),
                        "-c", "copy",
                        "-movflags", "+faststart",
                        str(arquivo_saida),
                    ]

                self._executar_cmd(cmd_final, log_cb)

                emit_prog(1.0, "Vídeo gerado com sucesso!")
                emit_log(f"SUCESSO! Arquivo salvo em: {arquivo_saida}", "SUCCESS")
                return arquivo_saida

        except InterruptedError:
            emit_log("Processo cancelado pelo usuário.", "WARNING")
            emit_prog(0.0, "Cancelado.")
            raise
        except Exception as e:
            emit_log(f"Erro durante a geração: {e}", "ERROR")
            emit_prog(0.0, f"Erro: {e}")
            raise
        finally:
            self._is_running = False
