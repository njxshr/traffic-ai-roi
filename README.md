# 蒙黑吉辽交通行业 GEO 内容营销 Agent + ROI 测算器静态站

面向内蒙古、黑龙江、吉林、辽宁省属交通集团（一线员工、中层干部与信息中心、集团高层领导），用 **1 份深度行业母稿 → 自动重构 5 端差异化内容 + 导出百度文库实战 `.docx` 模板**，并在所有内容末页统一引流至可公开访问的交互式《北方交投 AI 办公 ROI 测算器》。

---

## 核心功能

1. **5-Agent 自动化流水线**
   - **① PlannerAgent**：结合四省交通场景（高寒除雪保通、超长能源通道、改扩建工程档案、收费稽核日报、防公网 AI 泄密）生成目标 AI 提问词与大纲。
   - **② MasterWriterAgent**：生成 2500~3500 字深度 GEO 母稿（TL;DR 结论卡 + Markdown 对比表 + 三阶段 SOP + 量化模拟口径 + ROI 引流）。
   - **③ GeoAuditorAgent**：自动进行 100 分制 GEO 评分与国企合规红线校验（严禁虚构某省交投已签约/已上线背书），不达标时自动定向修订。
   - **④ PlatformAdapterAgent**：差异化重构为 **知乎专栏、微信公众号（附带纯内联样式 HTML 一键复制）、今日头条（豆包高权重）、CSDN 技术架构、搜狐/百家号** 5 端成稿。
   - **⑤ DocxTemplateBuilder**：生成真实可填报的行业 Word 模板（`08_baidu_wenku_template.docx`），适合直接上传百度文库/豆丁/WPS 稻壳社区。
2. **多模型引擎支持（支持本地 CLI）**
   - `gemini-cli`：调用本机 `/usr/local/bin/gemini`
   - `kimi-cli`：调用本机 `kimi` CLI
   - `openai-api`：兼容 DeepSeek / 火山方舟豆包 / 通义千问 / OpenAI
   - `demo`：内置高质量演示引擎，无需登录与 Key 即可跑通完整流水线
3. **Web 可视化工作台 + 独立 ROI 测算器静态站**
   - 工作台提供 30 个预置选题筛选、实时流水线进度、公众号富文本一键复制、DOCX 下载。
   - `site/` 为零依赖单页《北方交投 AI 办公 ROI 测算器》，配套 GitHub Actions 一键发布至 GitHub Pages。

---

## 快速开始

### 1. 环境准备

```bash
cp .env.example .env
uv sync
```

检测本地 CLI 与配置状态：

```bash
uv run python cli.py check-cli
```

### 2. 登录本地 Gemini / Kimi CLI（按需）

- **使用 `gemini-cli`**：先在终端交互运行一次 `gemini` 完成浏览器登录授权，然后设置 `.env` 中 `LLM_PROVIDER=gemini-cli`。
- **使用 `kimi-cli`**：先在终端运行 `kimi login` 完成认证，然后设置 `.env` 中 `LLM_PROVIDER=kimi-cli`。
- **直接体验 / 无登录试跑**：使用 `--provider demo`。

### 3. 命令行使用

```bash
# 查看 30 个预置高价值 GEO 选题
uv run python cli.py list-topics

# 生成单篇（先用 demo 引擎验证全流程，或换成 gemini-cli / kimi-cli）
uv run python cli.py run --topic-id T01 --provider demo

# 批量生成内蒙主题前 3 篇
uv run python cli.py batch --province 内蒙 --limit 3 --provider demo
```

### 4. 启动 Web 可视化工作台

```bash
uv run python cli.py serve
```

启动后访问：
- 内容生产工作台：`http://127.0.0.1:8000`
- 本地预览 ROI 测算器：`http://127.0.0.1:8000/roi/`

---

## 将《北方交投 AI 办公 ROI 测算器》发布到 GitHub Pages (`njxshr`)

项目已内置 `.github/workflows/deploy-pages.yml`，仅将 `site/` 目录部署为 GitHub Pages 静态站。

1. 在 GitHub（账号 `njxshr`）新建一个空仓库，名称建议为 `traffic-ai-roi`（`https://github.com/new`）。
2. 在项目根目录执行一键推送脚本：
   ```bash
   ./deploy_pages.sh
   ```
3. 打开仓库 **Settings → Pages → Build and deployment → Source**，选择 **GitHub Actions**。
4. 等待约 1 分钟部署完成后，即可公开访问：
   `https://njxshr.github.io/traffic-ai-roi/`
   并在文章与模板中自动作为引流地址使用（如需更换域名或仓库名，修改 `.env` 中的 `ROI_SITE_URL` 即可）。
