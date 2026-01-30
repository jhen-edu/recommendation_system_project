#!/usr/bin/env zsh
# setup_and_run.sh
# Creates a virtual environment (if missing), activates it, installs requirements, and runs the Streamlit app.
# Designed for macOS with zsh as default shell. Safe to run multiple times.

set -euo pipefail

# Project root (script location)
PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
VENV_DIR="$PROJECT_DIR/.venv"
REQUIREMENTS="$PROJECT_DIR/requirements.txt"
APP="$PROJECT_DIR/streamlit_app.py"

echo "Project dir: $PROJECT_DIR"

# Check python3
if ! command -v python3 >/dev/null 2>&1; then
  echo "python3 not found. Please install Python 3.8+ and try again." >&2
  exit 1
fi

# Create venv if it doesn't exist
if [ ! -d "$VENV_DIR" ]; then
  echo "Creating virtual environment at $VENV_DIR..."
  python3 -m venv "$VENV_DIR"
  echo "Virtual environment created."
else
  echo "Virtual environment already exists at $VENV_DIR"
fi

# Activate venv
# Note: sourcing inside a script activates only the script's shell. If you want to keep venv activated in your interactive shell, run: `source setup_and_run.sh` instead of `./setup_and_run.sh`.
source "$VENV_DIR/bin/activate"

# Upgrade pip and install requirements
echo "Upgrading pip..."
python -m pip install --upgrade pip setuptools wheel

if [ -f "$REQUIREMENTS" ]; then
  echo "Installing dependencies from requirements.txt..."
  pip install -r "$REQUIREMENTS"
else
  echo "No requirements.txt found at $REQUIREMENTS — skipping pip install." >&2
fi

# Sanity check: streamlit exists
if ! command -v streamlit >/dev/null 2>&1; then
  echo "streamlit not installed in venv. If your project doesn't need Streamlit, ignore this. Otherwise check requirements.txt." >&2
fi

# Run the Streamlit app (default port 8501)
if [ -f "$APP" ]; then
  echo "Launching Streamlit app: $APP"
  # Use exec so signal forwarding works and process replaces the shell
  exec streamlit run "$APP"
else
  echo "Streamlit app file not found at $APP" >&2
  exit 1
fi
