import asyncio
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# Auto-detecta e ativa .venv local se existir
_base_dir = Path(__file__).resolve().parent
_venv_lib = _base_dir / ".venv" / "lib"
if _venv_lib.exists():
    for _p in _venv_lib.glob("python*/site-packages"):
        if str(_p) not in sys.path:
            sys.path.insert(0, str(_p))

import edge_tts
import qrcode
from PIL import Image, ImageDraw, ImageFont

from version import (
    __app_name__,
    __version__,
    __author__,
    __author_email__,
    __author_role__,
    get_author_full_credit,
)

# ================= CONFIGURAÇÕES =================
PASTA_CLIPES = Path("clipes")
ARQUIVO_SAIDA = Path("video_final_clube_programadores.mp4")
NARRACAO_CUSTOM = Path("narracao.mp3")
MUSICA_FUNDO = Path("musica.mp3")

VOZ_PTBR = "pt-BR-AntonioNeural"  # Alternativa feminina: "pt-BR-FranciscaNeural"

ROTEIRO_NARRACAO = """
O futuro de uma cidade e das empresas locais começa quando a tecnologia trabalha a favor de quem produz. 
No Clube dos Programadores, nós conectamos inovação, sistemas sob medida e formação de talentos locais para desenvolver o seu município.
Nossos engenheiros Elson Tessarolo e Wanderlei Silva possuem larga experiência de mercado fundamentados na educação fundamental, básica e técnica e estão à disposição para prestar todos as informações sobre este importante projeto. Aponte a câmera pdo celular paro o QRCode disponibilizado e acesse nosso site "https://www.clubedosprogramadores.com.br". 

Nosso projeto de cursos é voltado e pensado em níveis desde o infantil com aulas que estimulam o desenvolvimento cognitivo e a cultura digital desde cedo, com material didático especialmente pensado para estimular o raciocínio lógicocomo programação em blocos para crianças com scratch júnior, passando pelo nível fundamental com lógica de programação desenvolvimento de códigos para adolescentes e, também para o nível médio e técnico, ensinando os diversos paradigmas de programação tais como o imperativo, declativo, funcional e programação orientada a objetos, além de unir conhecimentos de programação moderna auxiliada por Inteligência Artificial, automação comercial e industrial; preparando assim jovens e adultos para o mercado de trabalho.

Fomentamos a troca de conhecimento e o incentivo de locais apropriados cedidos por parceiros para discutir soluções colaborativas usando o consagrado formato "Café com T I" onde necessidades e demandas são apresentadas contruindo soluções que contribuem com o desenvolvimento humano e tecnológico do município.

Levamos soluções práticas para todos os setores da economia;
No Setor de Serviços e no Comércio, com automação, controle de portarias, gestão de condomínios e academias; na Indústria quatro ponto zero, com monitoramento e eficiência do chão de fábrica; e no Campo, com sensores e tecnologia AgroTech.

E para o Setor Público, criamos projetos customizados para Prefeituras, 
integrando secretarias com o "Município em Rede", implantação e customização do software público "e-Cidade", "Gestão Escolar" e o modelo cooperativo de "SISPUB - Sistema Público do Município".

Construa um processo, não apenas um produto.
Fale com Elson Tessarolo e Wanderlei Silva pelo WhatsApp vinte e sete, nove, nove nove meia cinco, quinze treze,
ou aponte a câmera para o QR Code e acesse clubedosprogramadores.com.br.
""".strip()

EXTENSOES_VIDEO = {".mp4", ".mov", ".mkv", ".webm", ".avi"}
# =================================================


def verificar_ffmpeg():
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        print("ERRO: 'ffmpeg' e/ou 'ffprobe' não encontrados.")
        print("Instale no Ubuntu com: sudo apt update && sudo apt install -y ffmpeg")
        sys.exit(1)


def rodar(cmd):
    subprocess.run(cmd, check=True)


def obter_info_video(caminho: Path):
    cmd = [
        "ffprobe",
        "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=width,height",
        "-show_entries", "format=duration",
        "-of", "json",
        str(caminho),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    dados = json.loads(res.stdout)
    stream = dados["streams"][0]
    duracao = float(dados["format"]["duration"])
    return int(stream["width"]), int(stream["height"]), duracao


def obter_duracao_audio(caminho: Path) -> float:
    cmd = [
        "ffprobe",
        "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(caminho),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return float(res.stdout.strip())


def carregar_fonte(tamanho: int, negrito: bool = False):
    candidatos = (
        [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        ]
        if negrito
        else [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        ]
    )
    for fonte in candidatos:
        if os.path.exists(fonte):
            return ImageFont.truetype(fonte, tamanho)
    try:
        return ImageFont.load_default(size=tamanho)
    except TypeError:
        return ImageFont.load_default()


def gerar_tela_final(caminho_png: Path, largura: int, altura: int):
    img = Image.new("RGB", (largura, altura), "#0f172a")
    draw = ImageDraw.Draw(img)

    draw.rectangle([0, 0, largura, int(altura * 0.02)], fill="#10b981")
    draw.rectangle([0, int(altura * 0.98), largura, altura], fill="#10b981")

    vertical = altura > largura
    f_titulo = carregar_fonte(int(min(largura, altura) * 0.062), negrito=True)
    f_sub = carregar_fonte(int(min(largura, altura) * 0.034), negrito=True)
    f_texto = carregar_fonte(int(min(largura, altura) * 0.028), negrito=False)
    f_peq = carregar_fonte(int(min(largura, altura) * 0.023), negrito=True)

    qr = qrcode.QRCode(box_size=10, border=2)
    qr.add_data("https://www.clubedosprogramadores.com.br")
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color="#0f172a", back_color="#ffffff").convert("RGB")

    qr_size = int(min(largura, altura) * (0.42 if vertical else 0.44))
    qr_img = qr_img.resize((qr_size, qr_size), Image.Resampling.NEAREST)

    if vertical:
        cx = largura // 2
        draw.text((cx, int(altura * 0.12)), "Clube dos Programadores", fill="#ffffff", font=f_titulo, anchor="mm")
        draw.text((cx, int(altura * 0.18)), "Tecnologia que desenvolve o seu município", fill="#93c5fd", font=f_sub, anchor="mm")

        pad = 20
        qx = cx - qr_size // 2
        qy = int(altura * 0.25)
        draw.rounded_rectangle([qx - pad, qy - pad, qx + qr_size + pad, qy + qr_size + pad], radius=24, fill="#ffffff")
        img.paste(qr_img, (qx, qy))

        draw.text((cx, qy + qr_size + 55), "Aponte a câmera para acessar o portal", fill="#34d399", font=f_peq, anchor="mm")

        y_info = qy + qr_size + 140
        linhas = [
            ("Representantes / Parceiros:", "#94a3b8", f_peq),
            ("Elson Tessarolo & Wanderlei Silva", "#ffffff", f_sub),
            ("WhatsApp: (27) 9 9965-1513", "#34d399", f_sub),
            ("contato@clubedosprogramadores.com.br", "#e2e8f0", f_texto),
            ("www.clubedosprogramadores.com.br", "#93c5fd", f_texto),
        ]
        for texto, cor, fonte in linhas:
            draw.text((cx, y_info), texto, fill=cor, font=fonte, anchor="mm")
            y_info += int(altura * 0.05)
    else:
        x_left = int(largura * 0.07)
        draw.text((x_left, int(altura * 0.16)), "Clube dos Programadores", fill="#ffffff", font=f_titulo)
        draw.text((x_left, int(altura * 0.27)), "Tecnologia que desenvolve o seu município.", fill="#93c5fd", font=f_sub)

        draw.text((x_left, int(altura * 0.42)), "Representantes / Parceiros:", fill="#94a3b8", font=f_peq)
        draw.text((x_left, int(altura * 0.47)), "Elson Tessarolo & Wanderlei Silva", fill="#ffffff", font=f_sub)
        draw.text((x_left, int(altura * 0.57)), "WhatsApp: (27) 9 9965-1513", fill="#34d399", font=f_sub)
        draw.text((x_left, int(altura * 0.67)), "E-mail: contato@clubedosprogramadores.com.br", fill="#e2e8f0", font=f_texto)
        draw.text((x_left, int(altura * 0.75)), "Portal: https://www.clubedosprogramadores.com.br", fill="#93c5fd", font=f_texto)

        pad = 20
        qx = int(largura * 0.67)
        qy = int((altura - qr_size) // 2) - 20
        draw.rounded_rectangle([qx - pad, qy - pad, qx + qr_size + pad, qy + qr_size + pad + 45], radius=22, fill="#ffffff")
        img.paste(qr_img, (qx, qy))
        draw.text((qx + qr_size // 2, qy + qr_size + 24), "Acesse o Portal Oficial", fill="#0f172a", font=f_peq, anchor="mm")

    img.save(caminho_png)


async def gerar_narracao_tts(caminho_mp3: Path):
    comunicacao = edge_tts.Communicate(ROTEIRO_NARRACAO, VOZ_PTBR, rate="+4%")
    await comunicacao.save(str(caminho_mp3))


def main():
    if "-h" in sys.argv or "--help" in sys.argv:
        print(f"🎬 {__app_name__} v{__version__} - Gerador Automático de Vídeo")
        print(f"Autor: {get_author_full_credit()}")
        print("\nUso:")
        print("  python3 app.py                               # Inicia a Interface Gráfica TCL/TK")
        print("  python3 gerar_video.py                       # Inicia a Interface Gráfica (ou CLI se sem display)")
        print("  python3 gerar_video.py --cli                 # Executa renderização diretamente no terminal")
        print("  python3 gerar_video.py --cli --formato 9:16  # Força formato 9:16 (Vertical Reels/Shorts)")
        print("  python3 gerar_video.py --cli --formato 16:9 # Força formato 16:9 (Horizontal YouTube)")
        return

    if "--cli" not in sys.argv:
        if os.environ.get("DISPLAY"):
            try:
                from app import VideoClubeApp
                app = VideoClubeApp()
                app.mainloop()
                return
            except Exception as e:
                print(f"[Aviso] Falha ao abrir interface gráfica: {e}. Executando modo terminal.")

    if "--cli" in sys.argv:
        verificar_ffmpeg()
        from config_manager import ConfigManager
        from video_engine import VideoEngine

        cfg_mgr = ConfigManager()
        cfg = cfg_mgr.load()
        engine = VideoEngine()

        if "--formato" in sys.argv:
            idx = sys.argv.index("--formato")
            if idx + 1 < len(sys.argv):
                cfg["resolucao_modo"] = sys.argv[idx + 1]

        print(f"🎬 {__app_name__} v{__version__} - Renderização Direta via Terminal")
        print(f"Autor:               {get_author_full_credit()}")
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
        return

    verificar_ffmpeg()

    if not PASTA_CLIPES.exists():
        PASTA_CLIPES.mkdir(parents=True)
        print(f"Pasta '{PASTA_CLIPES}' criada. Coloque seus vídeos do Google Flow dentro dela e rode novamente.")
        sys.exit(0)

    clipes = sorted([p for p in PASTA_CLIPES.iterdir() if p.suffix.lower() in EXTENSOES_VIDEO])
    if not clipes:
        print(f"Nenhum vídeo encontrado em '{PASTA_CLIPES}'. Coloque seus clipes (.mp4) lá dentro.")
        sys.exit(1)

    print(f"Encontrados {len(clipes)} clipes:")
    for c in clipes:
        print(f" - {c.name}")

    w0, h0, _ = obter_info_video(clipes[0])
    if h0 > w0:
        largura, altura = 1080, 1920
    else:
        largura, altura = 1920, 1080
    print(f"Resolução padronizada do vídeo final: {largura}x{altura}")

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)

        narracao_path = tmp / "narracao.mp3"
        if NARRACAO_CUSTOM.exists():
            print(f"Usando sua narração personalizada: {NARRACAO_CUSTOM}")
            shutil.copy(NARRACAO_CUSTOM, narracao_path)
        else:
            print(f"Gerando narração contínua em PT-BR ({VOZ_PTBR})...")
            asyncio.run(gerar_narracao_tts(narracao_path))

        dur_narracao = obter_duracao_audio(narracao_path)
        print(f"Duração da narração: {dur_narracao:.1f}s")

        segmentos = []
        dur_total_clipes = 0.0
        vf = (
            f"scale={largura}:{altura}:force_original_aspect_ratio=decrease,"
            f"pad={largura}:{altura}:(ow-iw)/2:(oh-ih)/2:color=#0f172a,"
            f"setsar=1,fps=30,format=yuv420p"
        )

        for idx, clipe in enumerate(clipes):
            seg = tmp / f"seg_{idx:03d}.mp4"
            print(f"Processando parte {idx + 1}/{len(clipes)}: {clipe.name}...")
            rodar([
                "ffmpeg", "-y", "-i", str(clipe),
                "-vf", vf,
                "-an",
                "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                str(seg),
            ])
            _, _, d = obter_info_video(seg)
            dur_total_clipes += d
            segmentos.append(seg)

        dur_tela_final = max(5.0, (dur_narracao - dur_total_clipes) + 2.0)
        print(f"Gerando tela final com QR Code ({dur_tela_final:.1f}s)...")
        tela_png = tmp / "tela_final.png"
        gerar_tela_final(tela_png, largura, altura)

        seg_final = tmp / "seg_final.mp4"
        rodar([
            "ffmpeg", "-y", "-loop", "1", "-i", str(tela_png),
            "-t", f"{dur_tela_final:.2f}",
            "-vf", "setsar=1,fps=30,format=yuv420p",
            "-an",
            "-c:v", "libx264", "-preset", "medium", "-crf", "20",
            str(seg_final),
        ])
        segmentos.append(seg_final)

        lista_txt = tmp / "lista.txt"
        lista_txt.write_text("\n".join([f"file '{s.name}'" for s in segmentos]), encoding="utf-8")

        video_mudo = tmp / "video_mudo.mp4"
        print("Unindo todas as cenas...")
        rodar([
            "ffmpeg", "-y", "-f", "concat", "-safe", "0",
            "-i", str(lista_txt),
            "-c", "copy",
            str(video_mudo),
        ])

        print(f"Finalizando '{ARQUIVO_SAIDA}'...")
        if MUSICA_FUNDO.exists():
            print(f"Misturando música de fundo: {MUSICA_FUNDO}")
            rodar([
                "ffmpeg", "-y",
                "-i", str(video_mudo),
                "-i", str(narracao_path),
                "-stream_loop", "-1", "-i", str(MUSICA_FUNDO),
                "-filter_complex", "[1:a]volume=1.0[voz];[2:a]volume=0.12[bg];[voz][bg]amix=inputs=2:duration=first:dropout_transition=2[aout]",
                "-map", "0:v:0", "-map", "[aout]",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                "-shortest", "-movflags", "+faststart",
                str(ARQUIVO_SAIDA),
            ])
        else:
            rodar([
                "ffmpeg", "-y",
                "-i", str(video_mudo),
                "-i", str(narracao_path),
                "-map", "0:v:0", "-map", "1:a:0",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                "-movflags", "+faststart",
                str(ARQUIVO_SAIDA),
            ])

    print(f"\nCONCLUÍDO! Vídeo gerado em: {ARQUIVO_SAIDA.resolve()}")


if __name__ == "__main__":
    main()
