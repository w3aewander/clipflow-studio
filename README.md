# 🎬 ClipFlow Studio

[![Versão](https://img.shields.io/badge/versão-1.3.1-blue.svg)](version.py)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![Licença](https://img.shields.io/badge/licença-Proprietária%20%2F%20Open--Source-green.svg)](LICENSE)
[![Interface](https://img.shields.io/badge/GUI-TCL%2FTK%20%28Tkinter%29-orange.svg)](app.py)
[![Banco de Dados](https://img.shields.io/badge/database-SQLite3-lightgrey.svg)](database.py)

> **Estúdio de Edição Automatizada de Vídeos com Narração Neural IA, Formatos 9:16 / 16:9 e Telas Finais Dinâmicas.**

Desenvolvido e arquitetado por **Wanderlei Silva do Carmo** (`contato@tecnologiaws.com.br`), *Engenheiro e Arquiteto de Software*.

---

## 📑 Sumário

- [1. Visão Geral da Solução](#1-visão-geral-da-solução)
- [2. Princípios de Arquitetura & Design](#2-princípios-de-arquitetura--design)
- [3. Diagrama de Arquitetura](#3-diagrama-de-arquitetura)
- [4. Especificação dos Componentes](#4-especificação-dos-componentes)
- [5. Modelo de Dados Relacional (SQLite3)](#5-modelo-de-dados-relacional-sqlite3)
- [6. Pipeline de Processamento de Vídeo & Áudio (FFmpeg)](#6-pipeline-de-processamento-de-vídeo--áudio-ffmpeg)
- [7. Motor de Narração Neural (Edge-TTS)](#7-motor-de-narração-neural-edge-tts)
- [8. Formatos Suportados (9:16 vs 16:9)](#8-formatos-suportados-916-vs-169)
- [9. Pré-requisitos & Instalação](#9-pré-requisitos--instalação)
- [10. Manual de Uso (GUI e CLI)](#10-manual-de-uso-gui-e-cli)
- [11. Boas Práticas & Clean Code](#11-boas-práticas--clean-code)
- [12. Autoria & Direitos](#12-autoria--direitos)

---

## 1. Visão Geral da Solução

O **ClipFlow Studio** automatiza o ciclo completo de produção de vídeos curtos ou longos a partir de múltiplos clipes brutos (gerados por inteligência artificial como Google Flow, gravados em smartphones ou câmeras profissionais).

### Principais Capacidades:
1. **Unificação Inteligente de Clipes:** Detecta, valida e une sequencialmente múltiplos fragmentos de vídeo respeitando ordenação numérica natural (`Clipe (1)`, `Clipe (2)` ... `Clipe (10)`).
2. **Narração Neural com IA Gratuita:** Síntese de voz neural ultra-realista via Microsoft Edge TTS com dezenas de vozes gratuitas em Português (Brasil e Portugal), Inglês e Espanhol, com ajuste de velocidade e prévia imediata.
3. **Formatos 9:16 (Vertical) e 16:9 (Horizontal):** Conversão automática sem distorções de aspecto, empregando barras laterais estilizadas em tom ardósia escuro (`#0f172a`) e tela final com enquadramento móvel para redes sociais.
4. **Tela Final Dinâmica com QR Code:** Gera canvas responsivo contendo QR Code navegável, título da produção, chamada para ação e informações de contato (WhatsApp, site, e-mail e representantes).
5. **Multi-projetos & Persistência com SQLite3:** Eliminação total de dados chumbados (*zero hardcoding*), permitindo gerenciar, clonar e alternar entre diferentes campanhas e clientes.

---

## 2. Princípios de Arquitetura & Design

O projeto adota práticas consolidadas de **Clean Architecture** e **SOLID**:

- **Separation of Concerns (SoC):** Cada camada possui responsabilidade estrita. A camada visual desconhece detalhes de montagem de comandos do FFmpeg ou queries SQL.
- **Zero Hardcoded Data:** Nenhuma configuração, texto de roteiro, número de telefone, link ou nome institucional é fixado em código. Todas as parametrizações partem do banco de dados relacional `clipflow.db`.
- **Thread-Safety & Desacoplamento de UI:** Processamentos intensivos de CPU/Rede rodam em threads apartadas (`threading.Thread`), comunicando-se com a thread principal do Tkinter via filas bloqueantes (`queue.Queue`) e *polling* com `after()`.
- **Reentrância de Conexão com SQLite:** Utilização de `threading.RLock()` garantindo sincronização atômica em cenários com gravações concorrentes de interface e processos em segundo plano.

---

## 3. Diagrama de Arquitetura

```text
+-----------------------------------------------------------------------------------+
|                            CAMADA DE APRESENTAÇÃO                                 |
|                                                                                   |
|    +-----------------------------+        +----------------------------------+    |
|    |      app.py (Tkinter GUI)   |        |   gerar_video.py (CLI / Entry)   |    |
|    | - Toolbar Projetos SQLite   |        | - Suporte a --cli, --formato     |    |
|    | - 4 Abas Especializadas     |        | - Suporte a --projeto            |    |
|    | - Player Prévia Áudio       |        | - Saída formatada para terminal  |    |
|    +--------------+--------------+        +-----------------+----------------+    |
+-------------------|-----------------------------------------|---------------------+
                    | (Eventos / Chamadas)                    |
                    v                                         v
+-----------------------------------------------------------------------------------+
|                         CAMADA DE APLICAÇÃO & SERVIÇOS                            |
|                                                                                   |
|    +-----------------------------+        +----------------------------------+    |
|    |      config_manager.py      |        |          tts_manager.py          |    |
|    | - Gerenciamento de Projetos |        | - Edge-TTS Wrapper Assíncrono    |    |
|    | - Sincronização em Tempo    |        | - Cache de Vozes & Filtros       |    |
|    |   Real com Banco de Dados   |        | - Player de Amostras de Voz      |    |
|    +--------------+--------------+        +-----------------+----------------+    |
+-------------------|-----------------------------------------|---------------------+
                    |                                         |
                    v                                         v
+-----------------------------------------------------------------------------------+
|                         CAMADA DE DADOS & MOTOR DE VÍDEO                          |
|                                                                                   |
|    +-----------------------------+        +----------------------------------+    |
|    |         database.py         |        |         video_engine.py          |    |
|    | - Conexão SQLite3 com RLock |        | - FFmpeg Pipeline Concat Demuxer |    |
|    | - Repositório de Projetos   |        | - Canvas Pillow para Tela Final  |    |
|    | - Migração Automática       |        | - Enquadramento 9:16 e 16:9      |    |
|    +--------------+--------------+        | - Mixagem de Áudio Multicanal    |    |
|                   |                       +-----------------+----------------+    |
|                   v                                         v                     |
|         [ clipflow.db (SQLite) ]                 [ FFmpeg / FFprobe ]             |
+-----------------------------------------------------------------------------------+
```

---

## 4. Especificação dos Componentes

| Módulo | Responsabilidade | Dependências Principais |
| :--- | :--- | :--- |
| **`version.py`** | Ponto único de verdade (*Single Source of Truth*) para versão (SemVer), nome da aplicação e créditos de autoria. | Padrão Python |
| **`database.py`** | Criação das tabelas relacional SQLite, pool de conexões com `sqlite3.Row`, CRUD completo de projetos e migração de esquemas. | `sqlite3`, `threading` |
| **`config_manager.py`** | Abstração orientada a objetos sobre o banco de dados. Expõe propriedades dinâmicas do projeto ativo. | `database.py` |
| **`tts_manager.py`** | Gerenciador de vozes neurais, prévias de áudio instantâneas via `ffplay`/`mpv` e geração assíncrona de arquivos `.mp3`. | `edge-tts`, `asyncio`, `subprocess` |
| **`video_engine.py`** | Motor de edição de vídeo: escala, aspect ratio, geração de tela final via Pillow, concatenação demuxer e multiplexação final. | `subprocess`, `PIL`, `qrcode` |
| **`app.py`** | Aplicação visual gráfica em TCL/TK com tema moderno (*dark slate/emerald*), 4 abas, barra de projetos SQLite e consoles coloridos. | `tkinter`, `ttk`, `queue` |
| **`gerar_video.py`** | Script de entrada unificado para inicialização da interface ou execução direta em linha de comando (CLI). | `config_manager.py`, `video_engine.py` |

---

## 5. Modelo de Dados Relacional (SQLite3)

O banco de dados local `clipflow.db` adota a seguinte estrutura relacional:

### Tabela `projetos`
Armazena campanhas completas com configurações independentes de vídeo e roteiro:

```sql
CREATE TABLE IF NOT EXISTS projetos (
    id                      INTEGER PRIMARY KEY AUTOINCREMENT,
    nome                    TEXT UNIQUE NOT NULL,
    titulo_video            TEXT NOT NULL DEFAULT '',
    subtitulo_video         TEXT NOT NULL DEFAULT '',
    clipes_dir              TEXT NOT NULL DEFAULT '',
    output_dir              TEXT NOT NULL DEFAULT '',
    nome_arquivo_saida      TEXT NOT NULL DEFAULT 'video_final.mp4',
    resolucao_modo          TEXT NOT NULL DEFAULT '📱 9:16 Vertical (1080x1920) - Reels, TikTok, Shorts, Stories',
    texto_narracao          TEXT NOT NULL DEFAULT '',
    voz_selecionada         TEXT NOT NULL DEFAULT 'pt-BR-AntonioNeural',
    velocidade_voz          TEXT NOT NULL DEFAULT '+0%',
    volume_voz              TEXT NOT NULL DEFAULT '+0%',
    incluir_tela_final      INTEGER NOT NULL DEFAULT 1,
    qr_link                 TEXT NOT NULL DEFAULT '',
    contato_representantes  TEXT NOT NULL DEFAULT '',
    contato_whatsapp        TEXT NOT NULL DEFAULT '',
    contato_email           TEXT NOT NULL DEFAULT '',
    contato_site            TEXT NOT NULL DEFAULT '',
    musica_fundo_path       TEXT NOT NULL DEFAULT '',
    volume_musica           INTEGER NOT NULL DEFAULT 12,
    created_at              TEXT NOT NULL,
    updated_at              TEXT NOT NULL
);
```

### Tabela `config_sistema`
Parâmetros globais e preferências de sessão:

```sql
CREATE TABLE IF NOT EXISTS config_sistema (
    chave       TEXT PRIMARY KEY,
    valor       TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);
```

---

## 6. Pipeline de Processamento de Vídeo & Áudio (FFmpeg)

O pipeline do `video_engine.py` opera nas seguintes etapas atômicas:

### Etapa 1: Inspeção de Streams (`ffprobe`)
Identifica a resolução nativa e taxa de quadros do primeiro clipe para determinar orientação automática se solicitado.

### Etapa 2: Normalização de Clipes (Filtro de Escala & Padding)
Cada clipe independente é reencodado temporariamente com resolução padronizada (1080x1920 ou 1920x1080) e SAR 1:1:
```bash
ffmpeg -y -i input.mp4 \
  -vf "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=#0f172a,setsar=1,fps=30,format=yuv420p" \
  -an -c:v libx264 -preset faster -crf 20 seg_001.mp4
```
> **Benefício Técnico:** A aplicação de `force_original_aspect_ratio=decrease` com padding centralizado impede qualquer deformação ou esticamento indevido de pixels.

### Etapa 3: Geração de Tela Final Adaptativa
Uma imagem PNG é desenhada em tempo real com Pillow contendo:
- Borda decorativa esmeralda (`#10b981`).
- QR Code gerado em memória de alta densidade.
- Tipografia escalada proporcionalmente à resolução.
- Ajuste de margens verticais para evitar áreas cobertas pelas interfaces do Instagram Reels e TikTok.
A imagem é convertida em vídeo estático com duração calculada para sincronizar perfeitamente com o término da fala:
```bash
ffmpeg -y -loop 1 -i tela_final.png -t <duracao> \
  -vf "setsar=1,fps=30,format=yuv420p" -an -c:v libx264 -preset faster -crf 20 seg_final.mp4
```

### Etapa 4: Concatenação sem Reencode (Concat Demuxer)
Os segmentos padronizados são unidos instantaneamente sem perda de qualidade:
```bash
ffmpeg -y -f concat -safe 0 -i lista.txt -c copy video_mudo.mp4
```

### Etapa 5: Mixagem de Áudio Multicanal com Sidechain Suave
Caso haja música de fundo configurada, o áudio da narração neural e a trilha sonora são mixados aplicando volume proporcional:
```bash
ffmpeg -y -i video_mudo.mp4 -i narracao.mp3 -stream_loop -1 -i musica.mp3 \
  -filter_complex "[1:a]volume=1.0[voz];[2:a]volume=0.12[bg];[voz][bg]amix=inputs=2:duration=first:dropout_transition=2[aout]" \
  -map 0:v:0 -map "[aout]" -c:v copy -c:a aac -b:a 192k -shortest -movflags +faststart video_final.mp4
```

---

## 7. Motor de Narração Neural (Edge-TTS)

O `tts_manager.py` integra a biblioteca `edge-tts` que se comunica via WebSocket com os servidores neurais de texto para fala:
- **Resiliência e Auto-Retry (v1.2.1):** Em caso de encerramento temporário de conexão do WebSocket (`close code 1000` / `ConnectionClosedBeforeAudio`), o motor aciona automaticamente até 4 tentativas com *backoff* exponencial e limpeza de buffer, evitando interrupções na interface.
- **Cache Local de Prévias:** As amostras de voz geradas para teste são cacheadas via hash MD5 em disco, eliminando chamadas repetidas à rede e garantindo reprodução imediata (0ms).
- **Vozes em Destaque:**
  - `pt-BR-AntonioNeural` (Masculino, natural, tom comercial e dinâmico)
  - `pt-BR-FranciscaNeural` (Feminino, suave, tom institucional)
  - `pt-BR-ThalitaMultilingualNeural` (Feminino, suporte a termos em inglês)
  - `pt-PT-DuarteNeural` e `pt-PT-RaquelNeural` (Português de Portugal)
- **Controles Dinâmicos:**
  - Velocidade de fala ajustável de `-10%` até `+20%`.
  - Prévia de escuta rápida com processo filho não-bloqueante (`ffplay`, `mpv` ou `aplay`).

---

## 8. Formatos Suportados (9:16 vs 16:9)

| Especificação | Formato 9:16 (Vertical) | Formato 16:9 (Horizontal) |
| :--- | :--- | :--- |
| **Dimensões** | `1080 x 1920` px (Full HD Vertical) | `1920 x 1080` px (Full HD Widescreen) |
| **Público-Alvo** | Dispositivos móveis, rolagem vertical | Smart TVs, desktops, monitores |
| **Plataformas** | TikTok, Instagram Reels, YouTube Shorts, Status WhatsApp | YouTube tradicional, LinkedIn, Vimeo |
| **Layout da Tela Final** | Centralizado vertical com QR Code no terço superior | Lado-a-lado: contatos à esquerda, QR Code à direita |

---

## 9. Pré-requisitos & Instalação

### Dependências de Sistema (Linux / Ubuntu / Debian)
```bash
sudo apt update
sudo apt install -y ffmpeg python3-tk
```

### Instalação das Dependências Python
```bash
# 1. Clone o repositório
git clone https://github.com/w3aewander/clipflow-studio.git
cd clipflow-studio

# 2. Crie o ambiente virtual
python3 -m venv .venv
source .venv/bin/activate

# 3. Instale os pacotes necessários
pip install -r requirements.txt
```

---

## 10. Manual de Uso (GUI e CLI)

### 1. Inicializando a Interface Gráfica
```bash
python3 app.py
```
*(ou simplesmente `python3 gerar_video.py` quando houver servidor gráfico ativo).*

#### Recursos da Interface:
- **Barra Superior de Projetos SQLite:** Alterne, crie (`➕ Novo`), clone (`📋 Duplicar`) ou remova projetos cadastrados no SQLite3.
- **Aba 1 (Clipes & Destino):** Navegador de pastas com detecção de arquivos de vídeo, ordenação natural e seleção de proporção 9:16 ou 16:9.
- **Aba 2 (Narração & Vozes):** Seleção de idioma, vozes neurais, velocidade da fala, botão de pré-escuta e editor de texto com contador de caracteres, palavras e estimativa de tempo.
- **Aba 3 (Tela Final & Trilha):** Personalização de contatos, link do QR Code com botão de pré-visualização instantânea e seletor de trilha musical.
- **Aba 4 (Console & Progresso):** Logs em tempo real com níveis coloridos (`INFO`, `SUCCESS`, `WARNING`, `ERROR`).

### 2. Execução pelo Terminal (Modo CLI)
Ideal para automações, rotinas de cron, servidores headless e pipelines de CI/CD:

```bash
# Renderização com o projeto ativo no SQLite
python3 gerar_video.py --cli

# Executando um projeto específico pelo nome
python3 gerar_video.py --cli --projeto "Campanha Black Friday"

# Forçando o formato 9:16 Vertical para redes sociais
python3 gerar_video.py --cli --formato 9:16

# Forçando o formato 16:9 Horizontal para YouTube
python3 gerar_video.py --cli --formato 16:9

# Exibição do manual de ajuda
python3 gerar_video.py --help
```

### 3. Executável Autônomo / Standalone (Sem Necessidade de Python)
O ClipFlow Studio pode ser executado diretamente como binário ELF Linux independente, sem depender de interpretador Python ou ambiente virtual configurado:

```bash
# Baixe a release no GitHub e descompacte:
tar -xzvf clipflow-studio-v1.3.0-linux-x86_64.tar.gz

# Dê permissão de execução:
chmod +x clipflow-studio

# Execute a Interface Gráfica:
./clipflow-studio

# Ou execute via linha de comando (CLI):
./clipflow-studio --cli --formato 9:16
```

#### Para compilar o executável a partir do código-fonte:
```bash
pip install pyinstaller
pyinstaller --name clipflow-studio --onefile --clean --collect-all edge_tts --collect-data certifi gerar_video.py
```

---

## 11. Boas Práticas & Clean Code

- **Nomes Significativos:** Funções e variáveis auto-explicativas em português claro e consistente.
- **Sem Efeitos Colaterais Ocultos:** Gravações de arquivos temporários utilizam o diretório `tempfile.TemporaryDirectory()`, com destruição automática de arquivos intermediários após a renderização.
- **Tratamento de Exceções Explícito:** Validações rigorosas antes de invocar sub-processos externos, evitando mensagens de erro genéricas para o usuário.
- **Cancelamento Limpo:** Interrupção controlada de processos filhos do FFmpeg sem deixar arquivos bloqueados ou memória zumbi.

---

## 12. Autoria & Direitos

- **Engenheiro e Arquiteto de Software:** Wanderlei Silva do Carmo
- **E-mail de Contato:** [contato@tecnologiaws.com.br](mailto:contato@tecnologiaws.com.br)
- **Versão:** `1.3.0`
- **Repositório Oficial:** [github.com/w3aewander/clipflow-studio](https://github.com/w3aewander/clipflow-studio)

---

*ClipFlow Studio - Criado com excelência para transformar roteiros e clipes em produções audiovisuais de alto impacto.*
