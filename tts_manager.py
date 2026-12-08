"""
Módulo de Gerenciamento de Vozes TTS Gratuitas (Edge TTS)
Permite listar vozes disponíveis, gerar arquivos de áudio e pré-escutar amostras de voz.
"""

import asyncio
import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, List, Optional


@dataclass
class VoiceInfo:
    short_name: str
    friendly_name: str
    gender: str
    locale: str
    display_label: str


# Fallback caso a rede esteja temporariamente instável
FALLBACK_VOICES: List[VoiceInfo] = [
    VoiceInfo(
        short_name="pt-BR-AntonioNeural",
        friendly_name="Microsoft Antonio Online (Natural) - Portuguese (Brazil)",
        gender="Male",
        locale="pt-BR",
        display_label="🇧🇷 Antonio (Brasil - Masculino)",
    ),
    VoiceInfo(
        short_name="pt-BR-FranciscaNeural",
        friendly_name="Microsoft Francisca Online (Natural) - Portuguese (Brazil)",
        gender="Female",
        locale="pt-BR",
        display_label="🇧🇷 Francisca (Brasil - Feminino)",
    ),
    VoiceInfo(
        short_name="pt-BR-ThalitaMultilingualNeural",
        friendly_name="Microsoft ThalitaMultilingual Online (Natural) - Portuguese (Brazil)",
        gender="Female",
        locale="pt-BR",
        display_label="🇧🇷 Thalita Multilíngue (Brasil - Feminino)",
    ),
    VoiceInfo(
        short_name="pt-PT-DuarteNeural",
        friendly_name="Microsoft Duarte Online (Natural) - Portuguese (Portugal)",
        gender="Male",
        locale="pt-PT",
        display_label="🇵🇹 Duarte (Portugal - Masculino)",
    ),
    VoiceInfo(
        short_name="pt-PT-RaquelNeural",
        friendly_name="Microsoft Raquel Online (Natural) - Portuguese (Portugal)",
        gender="Female",
        locale="pt-PT",
        display_label="🇵🇹 Raquel (Portugal - Feminino)",
    ),
    VoiceInfo(
        short_name="en-US-GuyNeural",
        friendly_name="Microsoft Guy Online (Natural) - English (United States)",
        gender="Male",
        locale="en-US",
        display_label="🇺🇸 Guy (EUA - Masculino)",
    ),
    VoiceInfo(
        short_name="en-US-JennyNeural",
        friendly_name="Microsoft Jenny Online (Natural) - English (United States)",
        gender="Female",
        locale="en-US",
        display_label="🇺🇸 Jenny (EUA - Feminino)",
    ),
    VoiceInfo(
        short_name="es-ES-AlvaroNeural",
        friendly_name="Microsoft Alvaro Online (Natural) - Spanish (Spain)",
        gender="Male",
        locale="es-ES",
        display_label="🇪🇸 Alvaro (Espanha - Masculino)",
    ),
    VoiceInfo(
        short_name="es-ES-ElviraNeural",
        friendly_name="Microsoft Elvira Online (Natural) - Spanish (Spain)",
        gender="Female",
        locale="es-ES",
        display_label="🇪🇸 Elvira (Espanha - Feminino)",
    ),
]


class TTSManager:
    """Gerencia a consulta de vozes neurais gratuitas e síntese de áudio."""

    def __init__(self):
        self._voices: List[VoiceInfo] = list(FALLBACK_VOICES)
        self._voice_map: Dict[str, VoiceInfo] = {v.short_name: v for v in self._voices}
        self._current_player_process: Optional[subprocess.Popen] = None

    def get_cached_voices(self) -> List[VoiceInfo]:
        return self._voices

    def find_voice_by_name(self, short_name: str) -> Optional[VoiceInfo]:
        return self._voice_map.get(short_name)

    async def fetch_voices_async(self) -> List[VoiceInfo]:
        import edge_tts

        try:
            raw_voices = await edge_tts.list_voices()
            parsed: List[VoiceInfo] = []

            for v in raw_voices:
                short = v.get("ShortName", "")
                locale = v.get("Locale", "")
                gender = v.get("Gender", "")
                friendly = v.get("FriendlyName", short)

                # Formata etiqueta amigável
                flag = "🌐"
                loc_lower = locale.lower()
                if "pt-br" in loc_lower:
                    flag = "🇧🇷"
                elif "pt-pt" in loc_lower:
                    flag = "🇵🇹"
                elif "en-us" in loc_lower:
                    flag = "🇺🇸"
                elif "es-" in loc_lower:
                    flag = "🇪🇸"
                elif "fr-" in loc_lower:
                    flag = "🇫🇷"
                elif "de-" in loc_lower:
                    flag = "🇩🇪"
                elif "it-" in loc_lower:
                    flag = "🇮🇹"

                # Nome simples da voz (ex: pt-BR-AntonioNeural -> Antonio)
                name_parts = short.split("-")
                simple_name = name_parts[-1].replace("Neural", "") if name_parts else short
                gender_label = "Feminino" if gender.lower() == "female" else "Masculino"
                display = f"{flag} {simple_name} ({locale} - {gender_label})"

                parsed.append(
                    VoiceInfo(
                        short_name=short,
                        friendly_name=friendly,
                        gender=gender,
                        locale=locale,
                        display_label=display,
                    )
                )

            # Ordenação prioritária: pt-BR primeiro, pt-PT depois, depois os demais
            def sort_key(v: VoiceInfo):
                loc = v.locale.lower()
                if "pt-br" in loc:
                    return (0, v.short_name)
                elif "pt-" in loc:
                    return (1, v.short_name)
                elif "en-us" in loc:
                    return (2, v.short_name)
                elif "es-" in loc:
                    return (3, v.short_name)
                return (4, v.locale, v.short_name)

            parsed.sort(key=sort_key)
            self._voices = parsed
            self._voice_map = {v.short_name: v for v in self._voices}
            return self._voices
        except Exception as e:
            print(f"[TTSManager] Não foi possível obter lista online: {e}. Usando fallback.")
            return self._voices

    def carregar_vozes_sincrono(self) -> List[VoiceInfo]:
        try:
            return asyncio.run(self.fetch_voices_async())
        except Exception:
            return self._voices

    async def sintetizar_async(
        self,
        texto: str,
        voz: str,
        caminho_saida: Path,
        velocidade: str = "+0%",
        volume: str = "+0%",
        max_tentativas: int = 4,
        retry_callback: Optional[Callable[[int, int, str], None]] = None,
    ) -> Path:
        import edge_tts

        caminho_saida = Path(caminho_saida).resolve()
        caminho_saida.parent.mkdir(parents=True, exist_ok=True)

        texto_limpo = texto.strip()
        if not texto_limpo:
            raise ValueError("O texto para narração está vazio.")

        rate = velocidade if velocidade.startswith(("+", "-")) else f"+{velocidade}"
        vol = volume if volume.startswith(("+", "-")) else f"+{volume}"

        ultimo_erro = None
        for tentativa in range(1, max_tentativas + 1):
            try:
                # Remove arquivo parcial se existir
                if caminho_saida.exists() and caminho_saida.stat().st_size == 0:
                    try:
                        caminho_saida.unlink()
                    except Exception:
                        pass

                comunicador = edge_tts.Communicate(
                    text=texto_limpo,
                    voice=voz,
                    rate=rate,
                    volume=vol,
                    connect_timeout=15,
                    receive_timeout=60,
                )
                await comunicador.save(str(caminho_saida))

                # Valida se o arquivo gerado existe e possui tamanho de áudio válido
                if caminho_saida.exists() and caminho_saida.stat().st_size > 300:
                    return caminho_saida
                else:
                    raise IOError("Áudio gerado incompleto ou com tamanho inválido.")

            except Exception as e:
                ultimo_erro = e
                if tentativa < max_tentativas:
                    tempo_espera = 0.6 * tentativa
                    if retry_callback:
                        retry_callback(tentativa, max_tentativas, str(e))
                    await asyncio.sleep(tempo_espera)

        raise RuntimeError(
            f"Não foi possível sintetizar a narração após {max_tentativas} tentativas. "
            f"Serviço de voz retornou: {ultimo_erro}"
        )

    def sintetizar(
        self,
        texto: str,
        voz: str,
        caminho_saida: Path,
        velocidade: str = "+0%",
        volume: str = "+0%",
        max_tentativas: int = 4,
        retry_callback: Optional[Callable[[int, int, str], None]] = None,
    ) -> Path:
        return asyncio.run(
            self.sintetizar_async(
                texto=texto,
                voz=voz,
                caminho_saida=caminho_saida,
                velocidade=velocidade,
                volume=volume,
                max_tentativas=max_tentativas,
                retry_callback=retry_callback,
            )
        )

    def parar_reproducao(self):
        if self._current_player_process:
            try:
                self._current_player_process.terminate()
                self._current_player_process.kill()
            except Exception:
                pass
            self._current_player_process = None

    def reproduzir_audio(self, caminho_audio: Path):
        self.parar_reproducao()
        player = None
        for cmd_name in ["ffplay", "mpv", "aplay"]:
            if shutil.which(cmd_name):
                player = cmd_name
                break

        if not player:
            raise RuntimeError("Nenhum reprodutor de áudio (ffplay, mpv, aplay) encontrado no sistema.")

        if player == "ffplay":
            cmd = ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", str(caminho_audio)]
        elif player == "mpv":
            cmd = ["mpv", "--no-video", str(caminho_audio)]
        else:
            cmd = ["aplay", str(caminho_audio)]

        self._current_player_process = subprocess.Popen(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    def testar_previa_voz(
        self,
        voz: str,
        texto_amostra: Optional[str] = None,
        velocidade: str = "+0%",
        log_callback: Optional[Callable[[str], None]] = None,
    ) -> Path:
        if not texto_amostra or not texto_amostra.strip():
            texto_amostra = (
                "Olá! Esta é uma demonstração da voz neural de alta fidelidade selecionada para a narração do seu vídeo."
            )
        else:
            # Pega as primeiras palavras ou frases para prévia rápida
            frases = [f.strip() for f in texto_amostra.split("\n") if f.strip()]
            texto_amostra = frases[0] if frases else "Teste de voz"
            if len(texto_amostra) > 140:
                texto_amostra = texto_amostra[:140] + "..."

        import hashlib
        hash_id = hashlib.md5(f"{voz}_{velocidade}_{texto_amostra}".encode("utf-8")).hexdigest()[:10]

        temp_dir = Path(tempfile.gettempdir()) / "clipflow_tts_cache"
        temp_dir.mkdir(parents=True, exist_ok=True)
        cached_file = temp_dir / f"prev_{voz}_{hash_id}.mp3"

        if cached_file.exists() and cached_file.stat().st_size > 500:
            self.reproduzir_audio(cached_file)
            return cached_file

        def on_retry(tentativa, max_tentativas, motivo):
            if log_callback:
                log_callback(
                    f"Conexão do serviço de voz oscilou. Reconectando automaticamente (Tentativa {tentativa + 1}/{max_tentativas})..."
                )

        self.sintetizar(
            texto=texto_amostra,
            voz=voz,
            caminho_saida=cached_file,
            velocidade=velocidade,
            retry_callback=on_retry,
        )
        self.reproduzir_audio(cached_file)
        return cached_file
