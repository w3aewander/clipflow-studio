# 🧠 ClipFlow Studio - Memória do Projeto & Diretrizes

Este documento registra as decisões de arquitetura, padrões adotados, modelo de dados e especificações técnicas do projeto para referência contínua.

---

## 📌 Identidade do Software & Metadados
- **Nome Oficial:** ClipFlow Studio
- **Versão Atual:** `1.3.1` (definida em `version.py`)
- **Autor e Arquiteto:** Wanderlei Silva do Carmo (`contato@tecnologiaws.com.br`), *Eng. Arq. Software*
- **Repositório GitHub:** `https://github.com/w3aewander/clipflow-studio`
- **Release Milestone:** `v1.3.1` (Robustez com validação defensiva de mídias e tratamento de clipes vazios)
- **Licença:** Proprietário / Comunidade Open-Source

---

## 🏛️ Clean Architecture & Padrões Adotados
1. **Compilação Standalone & Distribuição Autônoma (v1.3.0):**
   - Binário ELF 64-bit autossuficiente compilado com PyInstaller (`dist/clipflow-studio`), empacotando interpretador Python 3, Tkinter, bibliotecas Pillow, QRCode, Edge-TTS e certificados SSL.
   - Distribuição compactada `clipflow-studio-v1.3.0-linux-x86_64.tar.gz` anexada aos releases do GitHub para execução sem necessidade de ambiente virtual ou gerenciador de pacotes local.
2. **Layout Responsivo Dividido em 2 Colunas (Aba Clipes):**
   - Resolução de visualização para telas HD (1366x768) e Full HD maximizadas.
   - Coluna esquerda dedicada à visualização em alta resolução da fila de clipes (`ttk.Treeview` com numeração, nome e tamanho).
   - Coluna direita em grid compacto para configurações e acionamento rápido de execução.
   - Fixação do rodapé (`bottom_frame.pack(side="bottom")` antes do `notebook`) garantindo que a barra de status e botões de execução nunca sejam empurrados para fora da janela.
   - Tríplice acesso ao botão de execução: no topo da janela, dentro da Aba 1 e no rodapé permanente.
2. **Desacoplamento e Nada Chumbado (Zero Hardcoding):**
   - Roteiros, textos institucionais, links, telefones ou nomes específicos de empresas **não** ficam hardcoded no código.
   - O sistema é completamente aberto e versátil para atender criadores de conteúdo, empresas, instituições públicas, canais do YouTube e agências.
2. **Resiliência de Rede & Auto-Retry com Backoff Exponencial (Edge-TTS):**
   - Oscilações transitórias na conexão WebSocket com o Azure/Edge Speech (ex: `close code 1000` / `ConnectionClosedBeforeAudio`) são tratadas automaticamente com auto-retry e backoff exponencial (até 4 tentativas), sem interromper a experiência do usuário.
   - Sistema de cache inteligente com hash MD5 de prévia de voz (`clipflow_tts_cache`), permitindo reprodução instantânea (0ms) e sem novas chamadas de rede para trechos já sintetizados.
3. **Persistência Relacional via SQLite3 (`clipflow.db`):**
   - Conexões seguras com `threading.RLock()` e context managers.
   - Suporte completo a múltiplos projetos/templates (criar, duplicar, renomear, excluir e alternar).
   - Sincronização e auto-salvamento em tempo real a cada interação do usuário.
3. **Multi-threading Seguro na Interface TCL/TK:**
   - Todo processamento pesado (FFmpeg, síntese de áudio Edge-TTS, downloads e verificações) é executado em threads dedicadas em background.
   - Comunicação com a interface gráfica é feita exclusivamente via `queue.Queue` thread-safe.
4. **Validação Defensiva de Mídias e Tratamento de Clipes Vazios (v1.3.1):**
   - Arquivos com tamanho zero (0 bytes) ou corrompidos são identificados proativamente na listagem de clipes (`video_engine.py` e `app.py`).
   - A interface exibe avisos detalhados e amigáveis (`⚠️ arquivo - 0.0 MB (Arquivo Vazio)`) prevenindo falhas abruptas do FFprobe (`CalledProcessError: non-zero exit status 1`).
   - O pipeline protege tanto vídeos quanto áudios de trilha contra leituras de arquivos inexistentes ou zerados.

---

## 🗄️ Esquema do Banco de Dados SQLite3 (`database.py`)

### Tabela `projetos`
| Coluna | Tipo | Descrição |
| :--- | :--- | :--- |
| `id` | INTEGER PRIMARY KEY | Identificador único incremental |
| `nome` | TEXT UNIQUE | Nome do projeto/campanha |
| `titulo_video` | TEXT | Título exibido no vídeo e tela final |
| `subtitulo_video` | TEXT | Subtítulo ou chamada de ação |
| `clipes_dir` | TEXT | Diretório de origem dos clipes brutos |
| `output_dir` | TEXT | Diretório de destino do vídeo final |
| `nome_arquivo_saida` | TEXT | Nome do arquivo `.mp4` gerado |
| `resolucao_modo` | TEXT | `9:16 Vertical`, `16:9 Horizontal` ou `Automático` |
| `texto_narracao` | TEXT | Roteiro completo para a narração neural |
| `voz_selecionada` | TEXT | Código da voz neural (ex: `pt-BR-AntonioNeural`) |
| `velocidade_voz` | TEXT | Taxa de velocidade (ex: `+0%`, `+4%`) |
| `volume_voz` | TEXT | Ganho de volume da voz (ex: `+0%`) |
| `incluir_tela_final` | INTEGER | Booleano (1 para incluir, 0 para omitir) |
| `qr_link` | TEXT | URL apontada no QR Code dinâmico |
| `contato_representantes` | TEXT | Nome do apresentador ou contatos |
| `contato_whatsapp` | TEXT | WhatsApp ou telefone |
| `contato_email` | TEXT | E-mail de contato |
| `contato_site` | TEXT | Site oficial ou link do portal |
| `musica_fundo_path` | TEXT | Caminho do arquivo `.mp3` de fundo (opcional) |
| `volume_musica` | INTEGER | Volume relativo da trilha (0 a 50%) |
| `created_at` | TEXT | Timestamp ISO 8601 de criação |
| `updated_at` | TEXT | Timestamp ISO 8601 da última alteração |

### Tabela `config_sistema`
- Chave-valor para preferências globais da aplicação (ex: `projeto_ativo_id`).

---

## 🎬 Formatos Suportados
- **📱 9:16 Vertical (1080x1920):** Otimizado para Instagram Reels, TikTok, YouTube Shorts e Stories. Enquadra com bordas ardósia elegantes (`#0f172a`) e tela final adaptada verticalmente para smartphones.
- **🖥️ 16:9 Horizontal (1920x1080):** Padrão widescreen clássico para YouTube, TVs e computadores.
- **🔍 Automático:** Detecta a orientação do primeiro clipe e padroniza a linha do tempo.

---

## 🔧 Guia de Comandos
- **Interface Gráfica:** `python3 app.py` (ou `python3 gerar_video.py`)
- **CLI Padrão:** `python3 gerar_video.py --cli`
- **CLI com Projeto Específico:** `python3 gerar_video.py --cli --projeto "Meu Projeto"`
- **CLI com Forçamento de Formato:** `python3 gerar_video.py --cli --formato 9:16`
