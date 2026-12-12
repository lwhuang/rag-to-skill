---
name: rag-to-skill
disable-model-invocation: false
description: |
  從 JSONL（RAG 源文件）建立 ai Code Skill 的完整工作流程工具。
  涵蓋「從零到 100% 完成度」的七個階段：JSONL 掃描 → 架構規劃 → 骨架生成
  → 內容填充 → RAG 錨點標注 → 驗證稽核 → 最終交付。
  本 skill 完全獨立，不依賴任何特定 repo 的 CI 腳本，可帶到任意專案使用。
  何時觸發：
  - 使用者說「把這個 JSONL/RAG 轉成 skill」
  - 使用者說「幫我從這本書建立一個 skill」
  - 使用者有 .jsonl 檔案並想建立可分享的 ai Code skill
  - 使用者說「建立新的 skill，來源是 XXX」
  - 使用者說「我要把 paidRag 裡面的書做成技能」
  適用對象：skill 開發者、知識庫維護者、想把書/文件轉成可執行 AI 知識的任何人。
  典型提問：
  - 「把 紫微攻略.jsonl 做成 skill，名稱為 ebook-ziwei」
  - 「幫我從這本書建立一個 ebook- 開頭的 skill，100% 完成度」
  - 「這本書的 JSONL 要怎麼變成可以給別人用的 ebook skill？」
---

# RAG → Skill 建構工具

> 本 skill 是**流程工具**，不是領域知識。
> 目標：把任何 JSONL 格式的 RAG 源文件，轉換為結構完整、可驗證、可分享的 ai Code Skill。
> **來源網址整合規範**：若來源 JSONL 包含貼文或網頁原始網址（例如 `url`、`post_id` 或 `text` 中含有 `（來源網址: ...）`），在建立 references 與標注 RAG 錨點時，**必須**將該網址以超連結格式整合至錨點中，且在產出 Skill 的 `skill.md` 的「來源標註與回覆鐵律」中，亦須強制規範 AI 在回答時應附上該原始網址連結。
> **自動增量檢測規範**：在對任何 Skill 進行開發前，**必須**先檢查目標輸出目錄（即階段 0 選定的 `<SKILLS_ROOT>/<skill-name>`，並在所有候選基底中搜尋同名 skill）是否已存在 `skill.md` 與 `references/` 目錄。若已存在，請依來源類型進行判定：
>   1. **線上/頻繁更新來源（如 Threads 貼文、YouTube 影片、部落格網頁等，JSONL 或既有 references 包含線上 URL 連結者）**：**必須自動判定為增量更新情境（情境 B）**。嚴禁執行初始化或覆寫，應自動採用增量追加（Append）方式更新，以保留已有檔案的排版、標題及手動調整內容。
>   2. **靜態書籍來源（如 PDF、EPUB 等無線上 URL 連結者）**：由於使用者可能想要調整格式或整本重新生成，**必須主動向使用者詢問**要採用「1. 重新生成（情境 A，會覆寫既有檔案）」還是「2. 增量更新（情境 B）」，依使用者的選擇執行，禁止自行決定直接覆寫。
>   3. **已全部收錄**：`--find` 顯示錨點已涵蓋 JSONL 每一筆時，**不得**進入階段 1，直接回報「無需更新」。
> **電子書技能自動叫用與 YAML 格式規範**：所有以 `ebook-` 開頭的電子書技能，建立時**必須**於 YAML Frontmatter 明確寫出 `disable-model-invocation: false` 屬性（**預設開放模型自動叫用**；僅在使用者明確要求停用時才改為 `true`，且不得再於 `description` 加上「已停用」之類的說明），`description` 欄位**必須強制使用多行區塊標記 `description: |`**，其下各行（何時觸發、適用對象、典型提問）**一律縮排 2 個空格**。嚴禁將文字直接緊接在 `description:` 同一行或在換行時省略縮排，否則會導致 Antigravity 的 YAML 解析器報出 `could not find expected ':'` 語法錯誤。
> **輸出位置與交付報告規範**：輸出位置**由階段 0 的兩層選單決定**（不得依 session 工作目錄自行假設專案根）。各 agent 其他設定目錄是否要以 symbolic link 指向選定的目錄，由使用者自行處理，**本流程不替任何 agent 建立或修改連結**。全部完成後，**最終報告必須明確列出**：①輸出位置的**絕對路徑**（`<SKILLS_ROOT>/<skill-name>/`，若 `SKILLS_ROOT` 或其上層是連結，同時列出連結路徑與實際目標）；②產出的檔案清單（`skill.md` 與各 `references/` 檔）；③驗證結果；④選定的範圍與目標（例如「專案／.agents」）。若選定目錄之外的 agent 目錄（如專案內的 `.claude/skills`）沒有指向它的連結，僅在報告中提醒，不自行建立。
> **暫存檔清理規範（做完必清）**：每完成一本書的轉換、驗證並交付至目標目錄後，**必須自動執行暫存檔清理**，嚴禁將暫存檔案殘留在工作目錄或 Skill 目錄中。清理標的包含：
>   - Python 編譯快取：`__pycache__/`、`*.pyc`
>   - 建置與分析輔助指令碼：`build_*.py`、`scan_*.py`
>   - 分析結果記錄檔：`scan_*_result.txt`
>   - 轉換用中繼資料檔：`*.jsonl`
> 核心承諾：**100% 完成度** — 每個 JSONL entity 都有對應 reference，每個斷言都有 RAG 錨點，無 AI 編造。

---

## 一、適用前提

本 skill 需要：

1. **JSONL 來源文件**：任何 JSON Lines 格式，每行一個 JSON 物件
2. **目標輸出目錄**：新 skill 的放置路徑，**一開始必須先問使用者**（見「階段 0」：先選基底目錄，再選 agent）；候選由 `discover_roots.py` 產生，不得自行假設
3. **基本 CLI 環境**：`python3`、`bash`、`git`（可選）

若無現成 JSONL，先用以下工具轉換，再回來：

| 工具                    | 支援格式                                       | 指令                                       |
| --------------------- | ------------------------------------------ | ---------------------------------------- |
| `any_to_jsonl.py`     | **萬用**（PDF / EPUB / DOCX / PPTX / HTML...） | `python3 any_to_jsonl.py <file>`         |
| `pdf_to_jsonl.py`     | PDF（有文字層，TOC 分章）                           | `python3 pdf_to_jsonl.py <file.pdf>`     |
| `epub_to_jsonl.py`    | EPUB（spine 順序 + 標題萃取）                      | `python3 epub_to_jsonl.py <file.epub>`   |
| `pdf_ocr_to_jsonl.py` | **掃描版 PDF**（無文字層，LLM Vision OCR）           | `python3 pdf_ocr_to_jsonl.py <file.pdf>` |

腳本位置：`~/.agents/skills/rag-to-skill/`（或同 repo 根目錄）。
依賴：`pip install markitdown`（any）、`pip install pymupdf`（pdf/ocr）、`pip install anthropic`（ocr）、`pip install ebooklib beautifulsoup4`（epub）。
OCR 額外需要：`export ANTHROPIC_API_KEY=sk-ant-...`；先執行 `--dry-run` 估算費用。

---

## 階段 0：一開始先問輸出目錄（強制，任何動作之前）

在掃描 JSONL、建立任何檔案**之前**，先取得候選清單，再用 `AskUserQuestion` **依序問兩層，最後列出絕對路徑取得確認（0-4）**（非 Claude Code 的 agent 改用文字編號選單）。使用者已在指令中明確指定基底目錄、agent 或完整路徑時，直接採用該項，不重問。

### 0-1 取得候選

```bash
python3 <本 skill 目錄>/discover_roots.py "<JSONL 路徑>"      # 加 --json 可得結構化結果
```

腳本只使用任何人 clone 後都成立的線索，**不記住上次的選擇、不寫死任何一台電腦的路徑**。候選依固定順序產生：

1. **目前工作目錄**（永遠第一個；腳本標明它是否為 git 專案、此處有沒有同類 skill 庫）
2. **JSONL 所在專案**（JSONL 所在目錄的 git 根；不在 git 內則為所在目錄）——來源檔常在別處，輸出不一定要跟它放一起，但它是合理候選
3. **附近已有同前綴 skill 的目錄**（工作目錄的祖先與一層子目錄、JSONL 所在目錄的祖先；`.claude` 連到 `.agents` 的連結只算一次）
4. **家目錄**（全域）
5. **其他**（使用者自填）

相同路徑合併為一項，標籤並列。

### 0-2 第一層：基底目錄

選的是**基底目錄**（專案根），路徑**不含** `.agents`、`.claude` 等 agent 子路徑——那是第二層的事。

- 每個選項顯示完整絕對路徑與腳本輸出的狀態標籤。
- `AskUserQuestion` 最多 4 個選項（另有 Other 自填）：候選超過時依序保留「工作目錄、標建議者、JSONL 所在專案、家目錄」，其餘候選把完整清單寫在題目文字裡，使用者可用 Other 自填。
- 「（建議）」**只標有證據者**：即附近已有同類 skill，且只標數量最多的一個。工作目錄即使排第一，若腳本警告它不是 git 專案或沒有 skill 庫，題目文字必須明確寫出警告，且**不得**標「（建議）」。

範例（工作目錄恰是 skill 庫時）：

```
1. C:\Users\<user>\project\00.ebook（建議）   目前工作目錄；git 專案；已有 30 個 ebook-* skill
2. C:\Users\<user>\project\threads_post_extractor   JSONL 所在專案；git 專案
3. C:\Users\<user>   家目錄（全域）
```

### 0-3 第二層：agent（決定子路徑）

| agent | 基底是一般專案目錄 | 基底是家目錄（全域） |
| --- | --- | --- |
| `.agents`（通用，各 agent 設定再以 symbolic link 連過來） | `<基底>/.agents/skills` | `~/.agents/skills` |
| `.claude`（Claude Code） | `<基底>/.claude/skills` | `~/.claude/skills` |
| antigravity | `<基底>/.agent/skills`（注意是單數 `.agent`） | `~/.gemini/config/skills` |
| 其他 | 使用者自填完整的 skills 目錄 | 使用者自填完整的 skills 目錄 |

以 `python3 discover_roots.py --resolve <基底> <agents|claude|antigravity>` 取得實際路徑，不要自行拼接。

> 驗證狀態：`.agents`、`.claude` 的專案與全域路徑，已在本機實際看過。antigravity 專案路徑 `.agent/skills` 是依該專案內 `.agent/workflows` 的慣例推定，本機尚未見過實例；`~/.gemini/config/skills` 是依本機觀察，別台電腦不一定相同。不確定時請使用者確認。

### 0-4 列出絕對路徑並確認（硬性關卡，所有選項一律，不分專案或全域）

兩層都選完後，**先停下來**，依序做兩件事：

1. **先把下表以一般文字（markdown 表格）完整印在對話中**，不要塞進選單題目——題目裡只放一句簡短的確認問題：

| 項目 | 內容 |
| --- | --- |
| 來源 JSONL | 絕對路徑，及篇數（行數） |
| 基底目錄 | 絕對路徑，及狀態（git 專案與否、已有幾個同類 skill） |
| agent／範圍 | 第二層選擇的結果（例如 `.agents`，專案層或全域） |
| 輸出 skill 目錄 | `<SKILLS_ROOT>/<skill-name>/` 的**完整絕對路徑**；若路徑經過連結，同時列出連結目標 |
| 同名 skill 檢查 | 直接貼 `discover_roots.py "<JSONL>" --find <skill-name>` 的輸出（已存在位置、錨點覆蓋率、結論） |

2. 再用 `AskUserQuestion` 取得明確確認，題目一句話即可（例如「以上路徑正確嗎？」），選項：「確認，開始處理」／「改路徑」。同名檢查結論為「已全部收錄，無需更新」時，選項改為「結束（無需更新）」／「改路徑」／「仍要重新生成」。

**關卡規則**
- 使用者選「改路徑」：回到 0-2 重選，不得沿用舊值。
- **未取得確認前，不得進入階段 1（掃描 JSONL）及之後的任何階段**，也不得建立任何目錄或檔案；僅允許做唯讀的探測（`discover_roots.py`、`--find`、計算 JSONL 行數）。
- 取得確認後才開始「真正的索引工作」（階段 1 起），且之後不得改動已確認的輸出路徑；若中途發現路徑有誤，停止並重新回到 0-4。

### `--find` 的結論與處置

| 結論 | 意義 | 處置 |
| --- | --- | --- |
| 未找到 | 任何候選位置都沒有同名 skill | 情境 A，從零建立 |
| 已全部收錄，無需更新 | 錨點章號涵蓋 JSONL 每一筆 | **不進階段 1**，回報「無需更新」並結束；僅在使用者明確要求重新生成時才續行 |
| 需增量補入缺漏章號 | JSONL 有筆數尚無錨點 | 線上來源自動走情境 B 只補缺漏；靜態書籍依規範先問使用者 |
| 超出範圍章號 | skill 的章號比 JSONL 筆數多 | 疑似 JSONL 被截短或換版，**停下來問使用者**，不得自行增量或覆寫 |

> `--find` 的覆蓋率只比對錨點 `item_index=N` 的章號是否齊全，**不比對內容是否與 JSONL 一致**；內容層級的核對仍由階段 6 的 `validate.py` 負責。

### 規則

- 選定結果記為 `SKILLS_ROOT`，後續所有階段（含增量檢測、骨架腳本、驗證、交付報告）一律以它為準。
- 目錄不存在就建立；若 `SKILLS_ROOT` 本身或上層是 symbolic link／junction，內容寫進連結目標，報告同時列出兩個路徑。
- **增量檢測跨路徑**：用 `discover_roots.py "<JSONL>" --find <skill-name>` 在所有候選基底的各 agent skills 目錄搜尋同名 skill（以 realpath 去重），再依上表的結論與來源類型走增量、詢問重生或結束，避免選錯位置而重複建立。
- **交付後檢查**：若 `SKILLS_ROOT` 內沒有其他同類 skill、且不在 git 專案內，報告必須警告「此處看起來不是你的 skill 庫」。

---

## 二、七階段工作流程

```
┌──────────┐   ┌──────────┐   ┌──────────┐   ┌──────────┐
│ 1.SCAN   │ → │ 2.PLAN   │ → │ 3.SCAFFOLD│ → │ 4.BUILD  │
│ JSONL分析 │   │ 架構規劃  │   │ 骨架生成  │   │ 內容填充  │
└──────────┘   └──────────┘   └──────────┘   └──────────┘
                                                    │
┌──────────┐   ┌──────────┐   ┌──────────┐         │
│ 7.SHIP   │ ← │ 6.AUDIT  │ ← │ 5.ANCHOR │ ←───────┘
│ 交付/提交 │   │ 驗證稽核  │   │ 錨點標注  │
└──────────┘   └──────────┘   └──────────┘
```

| 階段          | 輸入             | 產出                                     | 完成條件                      |
| ----------- | -------------- | -------------------------------------- | ------------------------- |
| 1. SCAN     | JSONL 路徑       | schema 報告、entity 清單、章節樹                | 知道有幾個 item、schema 欄位、主要章節 |
| 2. PLAN     | entity 清單      | reference 檔分組方案、skill.md 大綱            | 每個 entity 都有歸屬 ref 檔      |
| 3. SCAFFOLD | 分組方案           | 空的 skill.md + references/ 目錄 + 空 ref 檔 | 目錄結構存在，frontmatter 完整     |
| 4. BUILD    | JSONL + ref 空檔 | 每個 ref 檔填滿 RAG 原文（忠實，不縮寫）              | 所有 entity 都有完整內容          |
| 5. ANCHOR   | 填完的 ref 檔      | 每個斷言都有 `> 來源:...` 標注                   | 錨點密度 ≥15/1000 行           |
| 6. AUDIT    | 完整 skill       | 驗證報告、無 AI 編造確認                         | validate.py 全綠            |
| 7. SHIP     | 驗證通過的 skill    | 輸出到階段 0 選定的 `SKILLS_ROOT`、交付報告（含輸出完整路徑）、工作目錄清理報告             | skill 可被觸發使用，且所有暫存檔（.jsonl, build_*.py, scan_*.py）已清空 |

---

## 三、Reference 目錄

| 檔案                                      | 內容                                             | 何時讀                |
| --------------------------------------- | ---------------------------------------------- | ------------------ |
| `references/01-quickstart.md`           | 5 分鐘快速啟動：完整指令序列，最簡情境                           | 已熟悉流程，想快速開始        |
| `references/02-jsonl-scan.md`           | 階段 1：JSONL 結構探索、schema 發現、entity 清單生成          | 拿到 JSONL 的第一件事     |
| `references/03-skill-scaffold.md`       | 階段 2-3：架構規劃 + skill 目錄骨架生成（含 skill.md 模板）      | 開始建立 skill 目錄結構時   |
| `references/04-content-build.md`        | 階段 4：從 JSONL 提取原文 → 寫入 ref 檔（含忠實原則）            | 填充 reference 內容時   |
| `references/05-anchor-protocol.md`      | 階段 5：RAG 錨點格式規範、寫法範例、常見錯誤                      | 在 ref 檔中加入來源標注時    |
| `references/06-validation-scripts.md`   | 階段 6：validate.py 獨立腳本（可複製到任何 repo），驗證邏輯        | 執行品質驗證前            |
| `references/07-completion-checklist.md` | 100% 完成度判準（Severe/Medium/Light）+ 交付前 checklist | 準備提交或分享 skill 前    |
| `references/08-case-example.md`         | 完整案例：ziwei 專案 紫微攻略.jsonl → skill 實戰走查          | 第一次用本 skill、想看完整案例 |
| `references/09-chat-log-guidelines.md`  | 聊天紀錄 RAG 技能建置指引：時序分割與 VS Code 雙重定位協定      | 處理聊天紀錄、長文對話或需要高精確跳轉導航時 |

---

## 四、典型呼叫流程

### 情境 A：從零開始建新 skill

```
使用者：「把 paidRag/大耕老師/紫微攻略.jsonl 做成 skill」

執行順序：
1. 讀 references/01-quickstart.md → 確認 5 步指令
2. 階段 1：按 references/02-jsonl-scan.md 掃描 JSONL
3. 階段 2-3：按 references/03-skill-scaffold.md 規劃 + 建目錄
4. 階段 4：按 references/04-content-build.md 逐 entity 填充
5. 階段 5：按 references/05-anchor-protocol.md 加錨點
6. 階段 6：按 references/06-validation-scripts.md 執行 validate.py
7. 階段 7：按 references/07-completion-checklist.md 確認後安裝
```

### 情境 B：已有 skill，要提升到 100% 完成度

```
使用者：「這個 skill 還沒完整，幫我對齊 RAG」

→ 跳過階段 1-3
→ 先執行 references/04-content-build.md §4.6 孤兒檢查，確認哪些 item 未被覆蓋
→ 從階段 4 補缺漏 entity 開始（references/04-content-build.md）
→ 重點讀 references/07-completion-checklist.md 找缺口
→ 執行 validate.py 找具體問題
```

### 情境 C：準備提交到 skill hub

```
使用者：「這個 skill 要給同事用，準備提交」

→ 直接讀 references/07-completion-checklist.md
→ 確認 skill 獨立性（不依賴外部 repo 路徑）
→ 執行完整 validate.py
→ 按 references/07-completion-checklist.md §六 獨立性 checklist
```

---

## 五、快速判斷：我現在在哪個階段？

```
有 JSONL，但還沒有 skill 目錄？
  → 從階段 1 開始（references/02-jsonl-scan.md 掃描 JSONL）
  → 熟練後可直接看 references/01-quickstart.md（壓縮指令版）

有 skill 目錄，但 references/ 是空的或不完整？
  → 從階段 4 開始（references/04-content-build.md）

skill 已填充，但缺來源標注？
  → 階段 5（references/05-anchor-protocol.md）

skill 看起來完整，要驗證？
  → 直接執行 references/06-validation-scripts.md 的 validate.py

要提交/分享？
  → references/07-completion-checklist.md §六 獨立性 checklist
```
