#!/usr/bin/env bash
# ============================================================
# ClipFlow Studio - Script Facilitador de Inicialização (WSL2 / Linux)
# ============================================================

set -e
DIR_ATUAL="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR_ATUAL"

echo "🎬 Inicializando ClipFlow Studio..."
echo "🖥️  Ambiente gráfico detectado: DISPLAY=$DISPLAY"

if [ -f "$DIR_ATUAL/.venv/bin/python3" ]; then
    exec "$DIR_ATUAL/.venv/bin/python3" "$DIR_ATUAL/gerar_video.py" "$@"
elif command -v python3 &>/dev/null; then
    exec python3 "$DIR_ATUAL/gerar_video.py" "$@"
elif [ -f "$DIR_ATUAL/dist/clipflow-studio" ]; then
    exec "$DIR_ATUAL/dist/clipflow-studio" "$@"
else
    echo "❌ Erro: Não foi possível localizar o interpretador python3 nem o binário compilado."
    exit 1
fi
