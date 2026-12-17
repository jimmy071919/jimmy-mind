# JimmyFlow — 輕量本機封閉式流程圖工具

專為繪製**標準流程圖（Flowchart）**打造的輕量化本機工具：**零外部套件、隨開即用、100% 所有檔案與匯出皆留在目前資料夾內**。

## 立即啟動（Docker Compose，推薦）

```bash
docker compose up -d --build
```

啟動後於瀏覽器開啟：`http://localhost:18420`

常用管理指令：

```bash
# 查看日誌
docker compose logs -f

# 停止並移除容器（./diagrams 內的流程圖會完整保留）
docker compose down

# 指定自訂連接埠啟動（預設 18420）
JIMMYFLOW_PORT=8080 docker compose up -d
```

## 本機直接啟動（無需 Docker）

```bash
./start.sh
```

或直接執行：

```bash
uv run --no-project --no-cache --offline python -B server.py
```

本機模式啟動後會自動開啟瀏覽器；用完後按終端機 `Ctrl+C` 或點擊介面右上角 `⏻` 按鈕即可安全關閉。

## 資料儲存與匯出方式

所有資料零外部依賴、不連網載入外部 CDN、不使用瀏覽器 `localStorage`：

- `diagrams/` — 所有流程圖皆以純文字 `.json` 自動即時儲存於此（Docker Compose 已自動掛載 `./diagrams:/app/diagrams`）
- **瀏覽器下載匯出** — 匯出 PNG、SVG、Mermaid (`.mmd`)、JSON 時直接透過瀏覽器觸發檔案下載
- `pyproject.toml` — `dependencies = []`（零外部套件相依）

## 主要功能

- **14 種標準流程圖元件**：開始/結束、處理步驟、圓角步驟、條件判斷（菱形）、輸入/輸出（平行四邊形）、文件、資料庫、子流程、準備、延遲、連接點、泳道/分組框、備註便條、純文字標籤
- **直覺拉線與自動延伸**：懸停任一節點四邊圓點拖曳即可建立箭頭連線；拖至空白處放開會自動建立下一步節點並連線
- **專業折線路由與分支標籤**：預設支援圓角直角折線（Orthogonal）、平滑曲線、直線，雙擊連線即可編輯「是 / 否 / 通過 / 退回」等標籤
- **精準排版與對齊**：8 方向自由縮放、智慧對齊參考線、網格吸附、多選批次移動/對齊/等距分布、一鍵縱向/橫向自動排版
- **豐富範本與雙向匯入匯出**：內建 5 種流程圖範本（基本流程、審批簽核、軟體開發發布、電商訂單、跨部門泳道），支援 PNG / SVG / Mermaid / JSON 匯出，以及 Mermaid / JSON 匯入自動排版

## 常用快捷鍵

| 快捷鍵 | 功能 |
|---|---|
| `拖曳四邊圓點` | 拉出連線箭頭（拖到空白處直接建立下一步） |
| `雙擊節點 / 連線` | 編輯節點文字或連線標籤（`Shift+Enter` 換行） |
| `雙擊空白處` | 快速新增處理步驟節點 |
| `V` / `H` | 切換選取框選模式 / 平移畫布模式 |
| `Space + 拖曳` | 臨時平移畫布；`滾輪` 縮放畫布 |
| `Shift+點選` / `框選` | 多選節點以批次移動、對齊或等距分布 |
| `方向鍵` | 微調選取節點位置（`Shift+方向鍵` 大步微調） |
| `Delete` / `Backspace` | 刪除選取節點或連線 |
| `Ctrl+Z` / `Ctrl+Y` | 復原 / 重做（最多 100 步） |
| `Ctrl+C` / `Ctrl+V` / `Ctrl+D` | 複製 / 貼上 / 快速重製 |
| `Ctrl+A` / `Ctrl+F` / `Ctrl+0` | 全選 / 搜尋 / 適應視窗大小 |
| `Ctrl+S` | 立即存檔 |

## MCP Server（讓 AI Agent 直接操作流程圖）

JimmyFlow 內建 **零外部套件相依的 MCP Server（stdio / JSON-RPC 2.0）**，讓支援 MCP 的 AI Agent（Antigravity、Claude Code、Claude Desktop、Cursor 等）可以直接建立、查詢、修改、自動排版與匯出 `./diagrams/` 中的流程圖；若瀏覽器同時開啟 JimmyFlow，畫面也會在 1.5 秒內自動同步顯示 Agent 的修改。

### 設定方式

參考 [mcp_config.example.json](./mcp_config.example.json)，將以下設定加入你的 MCP 設定檔（例如 Antigravity 的 `~/.gemini/config/mcp_config.json`）：

```json
{
  "mcpServers": {
    "jimmy-flow": {
      "command": "/path/to/jimmy-mind/start_mcp.sh",
      "args": []
    }
  }
}
```

### 提供的 MCP 工具（共 19 項）

- **查詢與探索**：`list_diagrams`、`get_diagram`（支援 `full` / `summary` / `mermaid`）、`list_shapes_and_themes`、`search_nodes`
- **建立與管理流程圖**：`create_diagram`（可套用範本或一次傳入 `nodes` + `edges` 並自動排版）、`import_mermaid`、`update_diagram_meta`、`duplicate_diagram`、`delete_diagram`、`replace_diagram_content`
- **節點與連線批次編輯**：`add_nodes`、`update_nodes`、`delete_nodes`、`add_edges`、`update_edges`、`delete_edges`
- **排版與匯出**：`auto_layout`（`TB` / `LR`）、`align_and_distribute`（對齊 / 等距分布 / 圖層前後）、`export_diagram`（匯出 `svg` / `mmd` / `json` 至 `./exports/`）

同時提供 MCP Resources：`jimmyflow://schema` 與 `jimmyflow://diagrams/{diagram_id}`。
