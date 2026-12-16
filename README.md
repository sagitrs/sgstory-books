# story-books · 故事书

> **翻开桌上的故事书 → 写下这一局 → 合上书本**

`story-books` 是一个彻底解耦的五层互动跑团与自主 AI 守秘人（Keeper）平台。整场游戏从选书、序言、出场角色到正文与终章合书，都被设计成「翻开桌上一本书并亲手写下这一局」的完整体验；终局合书后自动装订为不可篡改的个人成书档案，支持原味翻阅与多格式导出。

> **历史归档说明**：原 `sgstory-books` v1 代码完整保留在分支 [`archive/sgstory-books-legacy`](../../tree/archive/sgstory-books-legacy) 与标签 [`archive/legacy-2026-12-16`](../../tree/archive/legacy-2026-12-16)（commit `30377f93`）。

## 五层解耦架构

1. **`src/storybooks/platform/`** — 传输、鉴权、桌/预设房、SSE、Option A 单向出站长轮询与受保护媒体派发（零剧本感知，`STORYBOOKS_*` 中性配置）。
2. **`src/storybooks/engine/`** — 书本生命周期状态机（`cover → synopsis → casting → reading → epilogue → bound`）、OCC 串行仲裁队列、空间视角与遮罩、物理世界事实、按读者隔离的防剧透投影管道、原生装订成书编译器。
3. **`src/storybooks/rulesets/`** — 可插拔规则集（`coc7_d100`、`cairn_d100`、`narrative_freeform`），负责角色卡结构、检定结算与状态语义。
4. **`books/`**（及可选私有叠加目录 `books.local/` / `STORYBOOKS_EXTRA_BOOK_DIRS`）— 完全自包含的剧本包（清单、装帧 Token、世界与空间几何、纯函数规则与防剧透钩子、声明式扩展能力、专属资源与署名文件）。
5. **`web/`** — 统一“故事书”单页应用（桌面 1440px 跨页 / 移动端 390px 单页）+ 6 类声明式 UI 插槽宿主。

完整设计规格见 [docs/STORY-BOOKS-ARCHITECTURE.md](docs/STORY-BOOKS-ARCHITECTURE.md)，核心拍板记录见 [docs/DECISIONS.md](docs/DECISIONS.md)。

## 快速运行测试

```bash
PYTHONPATH=src python3 -B -m unittest discover -s tests -p "test_*.py"
```
