"""
Módulo de Gerenciamento e Persistência de Configurações
Salva e sincroniza automaticamente todas as preferências e dados inseridos pelo usuário.
"""

import json
import os
from pathlib import Path
from typing import Any, Dict

from version import __app_name__, __version__, __author__, __author_email__, __author_role__

CONFIG_FILE_NAME = "app_config.json"

DEFAULT_ROTEIRO = """O futuro de uma cidade e das empresas locais começa quando a tecnologia trabalha a favor de quem produz. 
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
ou aponte a câmera para o QR Code e acesse clubedosprogramadores.com.br.""".strip()

DEFAULT_CONFIG: Dict[str, Any] = {
    "clipes_dir": str(Path(__file__).resolve().parent / "clipes"),
    "output_dir": str(Path(__file__).resolve().parent),
    "nome_arquivo_saida": "video_final_clube_programadores.mp4",
    "titulo_video": "Clube dos Programadores",
    "subtitulo_video": "Tecnologia que desenvolve o seu município.",
    "texto_narracao": DEFAULT_ROTEIRO,
    "voz_selecionada": "pt-BR-AntonioNeural",
    "velocidade_voz": "+4%",
    "volume_voz": "+0%",
    "qr_link": "https://www.clubedosprogramadores.com.br",
    "contato_representantes": "Elson Tessarolo & Wanderlei Silva",
    "contato_whatsapp": "(27) 9 9965-1513",
    "contato_email": "contato@clubedosprogramadores.com.br",
    "contato_site": "www.clubedosprogramadores.com.br",
    "incluir_tela_final": True,
    "resolucao_modo": "Automático (Detectar clipes)",
    "musica_fundo_path": "",
    "volume_musica": 12,
}


class ConfigManager:
    """Gerencia a persistência síncrona em JSON."""

    def __init__(self, base_dir: Path = None):
        if base_dir is None:
            self.base_dir = Path(__file__).resolve().parent
        else:
            self.base_dir = Path(base_dir).resolve()

        self.config_file = self.base_dir / CONFIG_FILE_NAME
        self.data: Dict[str, Any] = {}
        self.load()

    def get_defaults(self) -> Dict[str, Any]:
        cfg = dict(DEFAULT_CONFIG)
        # Ajusta caminhos para o diretório base atual
        cfg["clipes_dir"] = str(self.base_dir / "clipes")
        cfg["output_dir"] = str(self.base_dir)
        return cfg

    def load(self) -> Dict[str, Any]:
        defaults = self.get_defaults()
        if not self.config_file.exists():
            self.data = defaults
            self.save()
            return self.data

        try:
            with open(self.config_file, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            # Mescla com defaults caso falte alguma chave nova
            self.data = defaults
            self.data.update(loaded)
        except Exception as e:
            print(f"[ConfigManager] Aviso ao carregar {self.config_file}: {e}. Usando padrões.")
            self.data = defaults
        return self.data

    def get(self, key: str, default: Any = None) -> Any:
        return self.data.get(key, default)

    def set(self, key: str, value: Any, auto_save: bool = True):
        self.data[key] = value
        if auto_save:
            self.save()

    def update(self, new_data: Dict[str, Any], auto_save: bool = True):
        self.data.update(new_data)
        if auto_save:
            self.save()

    def save(self):
        try:
            temp_file = self.config_file.with_suffix(".tmp")
            with open(temp_file, "w", encoding="utf-8") as f:
                json.dump(self.data, f, indent=2, ensure_ascii=False)
            temp_file.replace(self.config_file)
        except Exception as e:
            print(f"[ConfigManager] Erro ao salvar configurações: {e}")

    def reset_default(self):
        self.data = self.get_defaults()
        self.save()
        return self.data
