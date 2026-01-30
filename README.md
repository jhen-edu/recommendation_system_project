# Recommendation System Project

This repository contains a Streamlit-based recommendation system demo.

This README explains how to create and use a virtual environment and run the app using the provided script on macOS (zsh).

## What the script does

- Creates a Python virtual environment in `.venv` (if missing).
- Activates the virtual environment (for the script's shell).
- Upgrades pip, setuptools, and wheel.
- Installs dependencies from `requirements.txt` if present.
- Launches the Streamlit app `streamlit_app.py`.

## Quick start (recommended)

1. Open Terminal (zsh on macOS).
2. Make the script executable (one-time):

```zsh
chmod +x setup_and_run.sh
```

3. Run the script:

```zsh
./setup_and_run.sh
```

Notes:
- Running it with `./setup_and_run.sh` creates and uses the virtualenv inside the script's subshell and then launches Streamlit.
- If you want the virtualenv to remain activated in your interactive shell after the script finishes, `source` the script instead:

```zsh
source setup_and_run.sh
```

When you `source`, the venv activation will persist in your current shell session.

## Manual steps (if you prefer)

1. Create a venv (one-time):

```zsh
python3 -m venv .venv
```

2. Activate it in your current shell:

```zsh
source .venv/bin/activate
```

3. Install dependencies:

```zsh
python -m pip install --upgrade pip setuptools wheel
python -m pip install -r requirements.txt
```

4. Run the app:

```zsh
streamlit run streamlit_app.py
```

## Troubleshooting

- If `python3` is not found: install Python 3.8+ via Homebrew or python.org.
- If `streamlit` is missing after installation, check `requirements.txt` for streamlit entry or install it manually:

```zsh
pip install streamlit
```

- If port 8501 is busy, Streamlit will choose another port or you can pass `--server.port X` via environment variables or edit the `setup_and_run.sh` to include options.

## Notes

- The script is intentionally minimal and safe. It won't overwrite an existing `.venv`.
- If you prefer a different venv location, edit the `VENV_DIR` variable at the top of `setup_and_run.sh`.

