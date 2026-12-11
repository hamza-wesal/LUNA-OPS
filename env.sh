# source this: keeps every cache inside the project
export PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"
export UV_CACHE_DIR="$PROJECT_ROOT/.cache/uv"
export PIP_CACHE_DIR="$PROJECT_ROOT/.cache/pip"
export npm_config_cache="$PROJECT_ROOT/.cache/npm"
export XDG_CACHE_HOME="$PROJECT_ROOT/.cache/xdg"
export MPLCONFIGDIR="$PROJECT_ROOT/.cache/mpl"
export PYTHONPATH="$PROJECT_ROOT/src"
if [ -f "$PROJECT_ROOT/.venv/bin/activate" ]; then . "$PROJECT_ROOT/.venv/bin/activate"; fi
