# 🎬 ClipFlow Studio

> **Estúdio de Criação de Vídeos Automatizados com Narração Neural IA, Formatos 9:16 / 16:9 e Telas Finais Dinâmicas.**

Desenvolvido por **Wanderlei Silva do Carmo** (`<contato@tecnologiaws.com.br>`), *Eng. Arq. Software*.

---

## 🌟 Visão Geral

O **ClipFlow Studio** é uma aplicação completa e leve desenvolvida em **Python + TCL/TK** para automatizar o fluxo de edição de vídeo:
- Concatena e ordena automaticamente múltiplos clipes de vídeo (`Clipe (1)`, `Clipe (2)`...).
- Sintetiza narração contínua de alta fidelidade usando **Vozes Neurais Gratuitas da Microsoft (Edge TTS)**.
- Suporta nativamente os formatos **9:16 Vertical** (Reels, TikTok, Shorts) e **16:9 Horizontal** (YouTube clássico e TV).
- Gera automaticamente tela final institucional adaptativa com **QR Code dinâmico**, título, chamada e contatos.
- Mixagem inteligente de áudio (narração + trilha sonora opcional com controle de volume).
- **Persistência Relacional via SQLite3 (`clipflow.db`):** Gestão versátil de múltiplos projetos/templates (criar, duplicar, renomear e excluir), sem dados chumbados (zero hardcode).
- Interface gráfica amigável, responsiva, com logs em tempo real, cancelamento instantâneo e sincronização automática.

---

## 🚀 Formatos Suportados

| Formato | Resolução | Destino Recomendado |
| :--- | :---: | :--- |
| **📱 9:16 Vertical** | `1080x1920` | Instagram Reels, TikTok, YouTube Shorts, Stories/Status |
| **🖥️ 16:9 Horizontal** | `1920x1080` | YouTube Widescreen, TVs, Desktop, LinkedIn |
| **🔍 Automático** | Dinâmico | Detecta a proporção nativa do primeiro clipe do projeto |

---

## 🛠️ Pré-requisitos do Sistema

No Ubuntu / Debian:
```bash
sudo apt update
sudo apt install -y ffmpeg python3-tk
```

---

## 📦 Instalação

1. Clone o repositório:
```bash
git clone https://github.com/w3aewander/clipflow-studio.git
cd clipflow-studio
```

2. Crie e ative um ambiente virtual:
```bash
python3 -m venv .venv
source .venv/bin/activate
```

3. Instale as dependências:
```bash
pip install -r requirements.txt
```

---

## 🖥️ Como Executar

### 1. Interface Gráfica (Recomendado)
```bash
python3 app.py
```
*(ou simplesmente `python3 gerar_video.py`)*

### 2. Modo Terminal (CLI)
Para servidores ou renderizações em lote sem interface gráfica:
```bash
# Renderização com configurações persistidas no SQLite3
python3 gerar_video.py --cli

# Executando um projeto específico cadastrado no SQLite3
python3 gerar_video.py --cli --projeto "Campanha Shorts"

# Forçando o formato 9:16 Vertical (Reels / TikTok)
python3 gerar_video.py --cli --formato 9:16

# Forçando o formato 16:9 Horizontal (YouTube)
python3 gerar_video.py --cli --formato 16:9
```

---

## 👨‍💻 Autor e Créditos

- **Autor:** Wanderlei Silva do Carmo
- **E-mail:** [contato@tecnologiaws.com.br](mailto:contato@tecnologiaws.com.br)
- **Função:** Eng. Arq. Software
- **Versão:** 1.2.0

---

## 📄 Licença

Proprietário. Todos os direitos reservados.
*(Previsto para lançamento open-source para a comunidade).*
