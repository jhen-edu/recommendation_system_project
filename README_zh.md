# Recommendation System Project（推薦系統示範）

此專案為一個基於 Streamlit 的推薦系統示範。此文件為中文說明，包含如何建立/使用虛擬環境並快速啟動範例應用。

## 腳本會做的事

- 在專案根目錄建立 Python 虛擬環境 `.venv`（若不存在）。
- 在腳本的執行環境中啟動虛擬環境。
- 升級 pip、setuptools、wheel。
- 若存在 `requirements.txt` 則安裝相依套件。
- 啟動位於 `streamlit_app.py` 的 Streamlit 應用程式。

## 快速開始

1. 開啟 Terminal（預設 zsh）並切換到專案目錄：

```zsh
cd recommendation_system_project
```

2. 讓啟動腳本具有執行權限（僅需一次）：

```zsh
chmod +x setup_and_run.sh
```

3. 執行腳本（會建立 venv、安裝套件，並啟動 Streamlit）：

```zsh
./setup_and_run.sh
```

備註：
- 以 `./setup_and_run.sh` 執行時，腳本會在其子殼層中啟動虛擬環境並啟動 Streamlit，執行期間會看到 Streamlit 的輸出。
- 若希望在目前互動式 shell 中保留並啟動虛擬環境，請使用 `source`：

```zsh
source setup_and_run.sh
```

使用 `source` 後，虛擬環境會在你目前的終端機 session 中保持啟動狀態。

## 手動步驟

1. 建立虛擬環境（一次性）：

```zsh
python3 -m venv .venv
```

2. 在目前 shell 中啟動虛擬環境：

```zsh
source .venv/bin/activate
```

3. 安裝依賴套件：

```zsh
python -m pip install --upgrade pip setuptools wheel
python -m pip install -r requirements.txt
```

4. 啟動 Streamlit 應用：

```zsh
streamlit run streamlit_app.py
```

## 疑難排解

- 找不到 `python3`：請安裝 Python 3.8+（可使用 Homebrew 或至 python.org 下載安裝）。
- 安裝完成後仍找不到 `streamlit`：請確認 `requirements.txt` 是否含有 `streamlit`，或手動安裝：

```zsh
pip install streamlit
```

- 若預設埠號 8501 被佔用：Streamlit 通常會自動選擇另一個埠；或可改用 `--server.port` 指定埠號，例如：

```zsh
streamlit run streamlit_app.py --server.port 8502
```

（或可在 `setup_and_run.sh` 中加入環境變數或參數支援）

## 備註

- 腳本設計盡量簡單且安全；若 `.venv` 已存在，腳本不會覆寫它。
- 若你想把虛擬環境放在其他路徑，可在 `setup_and_run.sh` 檔案頂端修改 `VENV_DIR` 變數。
- 若需要 Windows 支援（PowerShell / cmd），可以另外加入對應的啟動腳本（例如 `setup_and_run.ps1`）。


