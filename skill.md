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
> **自動增量檢測規範**：在對任何 Skill 進行開發前，**必須**先檢查目標輸出目錄（即階段 0 選定的 `<SKILLS_ROOT>/<skill-name>`）是否已存在 `skill.md` 與 `references/` 目錄。若已存在，請依來源類型進行判定：
>   1. **線上/頻繁更新來源（如 Threads 貼文、YouTube 影片、部落格網頁等，JSONL 或既有 references 包含線上 URL 連結者）**：**必須自動判定為增量更新情境（情境 B）**。嚴禁執行初始化或覆寫，應自動採用增量追加（Append）方式更新，以保留已有檔案的排版、標題及手動調整內容。
>   2. **靜態書籍來源（如 PDF、EPUB 等無線上 URL 連結者）**：由於使用者可能想要調整格式或整本重新生成，**必須主動向使用者詢問**要採用「1. 重新生成（情境 A，會覆寫既有檔案）」還是「2. 增量更新（情境 B）」，依使用者的選擇執行，禁止自行決定直接覆寫。
> **電子書技能自動叫用與 YAML 格式規範**：所有以 `ebook-` 開頭的電子書技能，建立時**必須**於 YAML Frontmatter 明確寫出 `disable-model-invocation: false` 屬性（**預設開放模型自動叫用**；僅在使用者明確要求停用時才改為 `true`，且不得再於 `description` 加上「已停用」之類的說明），`description` 欄位**必須強制使用多行區塊標記 `description: |`**，其下各行（何時觸發、適用對象、典型提問）**一律縮排 2 個空格**。嚴禁將文字直接緊接在 `description:` 同一行或在換行時省略縮排，否則會導致 Antigravity 的 YAML 解析器報出 `could not find expected ':'` 語法錯誤。
> **輸出位置與交付報告規範**：輸出位置**由階段 0 的選單決定**（不得自行假設全域或專案）。各 agent 其他設定目錄是否要以 symbolic link 指向選定的目錄，由使用者自行處理，**本流程不替任何 agent 建立或修改連結**。全部完成後，**最終報告必須明確列出**：①輸出位置的**絕對路徑**（`<SKILLS_ROOT>/<skill-name>/`，若 `SKILLS_ROOT` 或其上層是連結，同時列出連結路徑與實際目標）；②產出的檔案清單（`skill.md` 與各 `references/` 檔）；③驗證結果；④選定的範圍與目標（例如「專案／.agents」）。若選定目錄之外的 agent 目錄（如專案內的 `.claude/skills`）沒有指向它的連結，僅在報告中提醒，不自行建立。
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
2. **目標輸出目錄**：新 skill 的放置路徑，**一開始必須先問使用者**（見「階段 0」：範圍＝專案／全域，目標＝`.agents`／`.claude`／antigravity／其他）；建議預設為專案範圍的 `.agents/skills/`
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

在掃描 JSONL、建立任何檔案**之前**，第一個動作就是用 `AskUserQuestion` **一次問兩題**（非 Claude Code 的 agent 改用文字編號選單）。使用者已在指令中明確指定範圍、目標或完整路徑時，直接採用，不重問。

**題 1：輸出範圍**
1. 專案（建議）：只在目前專案可用；問題說明中先列出偵測到的專案根（git 根，非 git 則為目前工作目錄）
2. 全域：所有專案都能用；說明中註明「會影響所有專案」

**題 2：輸出到哪個 agent 的目錄**
1. `.agents`（建議）：通用位置，各 agent 的設定再以 symbolic link 連過來
2. `.claude`：Claude Code
3. antigravity：Antigravity
4. 其他：由使用者自填完整的 skills 根目錄路徑

**路徑對照**（組合出 `SKILLS_ROOT`，skill 實際放在 `SKILLS_ROOT/<skill-name>/`）：

| 目標 | 專案範圍 | 全域範圍 |
| --- | --- | --- |
| `.agents` | `<專案根>/.agents/skills` | `~/.agents/skills` |
| `.claude` | `<專案根>/.claude/skills` | `~/.claude/skills` |
| antigravity | `<專案根>/.agent/skills`（注意是單數 `.agent`） | `~/.gemini/config/skills`（依本機觀察；若使用者另有設定以其為準） |
| 其他 | 使用者自填 | 使用者自填 |

> 驗證狀態：`.agents`、`.claude`（專案與全域）與 antigravity 全域路徑，已在本機實際看過；antigravity **專案**路徑 `.agent/skills` 是依該專案內 `.agent/workflows` 的慣例推定，本機尚未見過實例，不確定時請使用者確認。

**規則**
- 選定結果記為 `SKILLS_ROOT`，後續所有階段（含增量檢測、骨架腳本、驗證、交付報告）一律以它為準。
- 目錄不存在就建立；若 `SKILLS_ROOT` 本身或上層是 symbolic link／junction，內容寫進連結目標，報告同時列出兩個路徑。
- 全域範圍或「其他」指向家目錄以外時，先向使用者複述最終絕對路徑並取得確認再動手。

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
| 7. SHIP     | 驗證通過的 skill    | 輸出到專案 `.agents/skills/`、交付報告（含輸出完整路徑）、工作目錄清理報告             | skill 可被觸發使用，且所有暫存檔（.jsonl, build_*.py, scan_*.py）已清空 |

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
