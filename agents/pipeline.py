"""5-Agent 流水线总编排器。"""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from .adapter import PlatformAdapterAgent
from .auditor import GeoAuditorAgent
from .config import OUTPUT_DIR, Settings, get_settings
from .docx_builder import DocxTemplateBuilder
from .llm_client import LLMClient
from .planner import PlannerAgent
from .writer import MasterWriterAgent

ProgressCallback = Callable[[str, str, int], None]


def _safe_slug(text: str, max_len: int = 24) -> str:
    cleaned = re.sub(r"[^\w\u4e00-\u9fff-]+", "_", text).strip("_")
    return (cleaned[:max_len] or "topic").strip("_")


class ContentPipeline:
    """串联策划、母稿撰写、GEO/合规审计、5端改写与 DOCX 模板构建。"""

    def __init__(
        self,
        provider: str | None = None,
        settings: Settings | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.llm = LLMClient(provider=provider, settings=self.settings)
        self.planner = PlannerAgent(self.llm)
        self.writer = MasterWriterAgent(self.llm, self.settings)
        self.auditor = GeoAuditorAgent(self.llm)
        self.adapter = PlatformAdapterAgent(self.llm, self.settings)
        self.docx_builder = DocxTemplateBuilder(self.settings)

    def run(
        self,
        topic: dict[str, Any],
        on_progress: ProgressCallback | None = None,
    ) -> dict[str, Any]:
        def notify(step: str, message: str, percent: int) -> None:
            if on_progress:
                on_progress(step, message, percent)

        topic_id = topic.get("id", "CUSTOM")
        slug = _safe_slug(topic.get("title", "topic"))
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        run_id = f"{stamp}_{topic_id}_{slug}"
        run_dir = OUTPUT_DIR / run_id
        run_dir.mkdir(parents=True, exist_ok=True)

        # Step 1: 策划大纲
        notify("planner", "正在拆解省份特征与 AI 提问词，生成 GEO 大纲...", 15)
        outline_md = self.planner.run(topic)
        (run_dir / "01_outline.md").write_text(outline_md, encoding="utf-8")

        # Step 2: 撰写深度母稿
        notify("writer", "正在撰写 2500~3500 字深度 GEO 母稿...", 38)
        master_md = self.writer.run(topic, outline_md)

        # Step 3: GEO 评分与合规校验
        notify("auditor", "正在执行 GEO 评分与国企合规红线质检...", 58)
        master_md, audit_res = self.auditor.run(master_md, self.settings.roi_site_url)
        (run_dir / "02_master_article.md").write_text(master_md, encoding="utf-8")

        # Step 4: 5 端差异化改写
        notify("adapter", "正在重构知乎 / 公众号富文本 / 头条 / CSDN / 搜狐百家号版本...", 78)
        adapted = self.adapter.run(topic, master_md)
        (run_dir / "03_zhihu.md").write_text(adapted["zhihu"], encoding="utf-8")
        (run_dir / "04_wechat.md").write_text(adapted["wechat_md"], encoding="utf-8")
        (run_dir / "04_wechat.html").write_text(adapted["wechat_html"], encoding="utf-8")
        (run_dir / "05_toutiao.md").write_text(adapted["toutiao"], encoding="utf-8")
        (run_dir / "06_csdn_tech.md").write_text(adapted["csdn"], encoding="utf-8")
        (run_dir / "07_sohu_baijia.md").write_text(adapted["sohu_baijia"], encoding="utf-8")

        # Step 5: 生成百度文库实战 DOCX 模板
        notify("docx", "正在构建百度文库可填报实战 DOCX 模板...", 92)
        docx_path = run_dir / "08_baidu_wenku_template.docx"
        self.docx_builder.build(topic, docx_path)

        meta = {
            "run_id": run_id,
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "provider": self.llm.provider,
            "roi_site_url": self.settings.roi_site_url,
            "topic": topic,
            "audit": audit_res.to_dict(),
            "files": {
                "outline": "01_outline.md",
                "master": "02_master_article.md",
                "zhihu": "03_zhihu.md",
                "wechat_md": "04_wechat.md",
                "wechat_html": "04_wechat.html",
                "toutiao": "05_toutiao.md",
                "csdn": "06_csdn_tech.md",
                "sohu_baijia": "07_sohu_baijia.md",
                "docx": "08_baidu_wenku_template.docx",
            },
        }
        (run_dir / "meta.json").write_text(
            json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        notify("done", f"生成完成！GEO 评分：{audit_res.score}/100", 100)
        return meta
