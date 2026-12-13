"""配置加载与领域知识库读取模块。"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
KNOWLEDGE_DIR = BASE_DIR / "knowledge"
OUTPUT_DIR = BASE_DIR / "output"
SITE_DIR = BASE_DIR / "site"

load_dotenv(BASE_DIR / ".env")


@dataclass
class Settings:
    """运行环境配置。"""

    llm_provider: str
    gemini_bin: str
    gemini_model: str
    kimi_bin: str
    kimi_model: str
    llm_base_url: str
    llm_api_key: str
    llm_model: str
    llm_timeout_seconds: int
    roi_site_url: str
    web_host: str
    web_port: int


def get_settings() -> Settings:
    """从环境变量读取最新配置。"""
    load_dotenv(BASE_DIR / ".env", override=True)
    return Settings(
        llm_provider=os.getenv("LLM_PROVIDER", "gemini-cli").strip() or "gemini-cli",
        gemini_bin=os.getenv("GEMINI_BIN", "gemini").strip() or "gemini",
        gemini_model=os.getenv("GEMINI_MODEL", "").strip(),
        kimi_bin=os.getenv("KIMI_BIN", "kimi").strip() or "kimi",
        kimi_model=os.getenv("KIMI_MODEL", "").strip(),
        llm_base_url=os.getenv("LLM_BASE_URL", "https://api.deepseek.com/v1").strip(),
        llm_api_key=os.getenv("LLM_API_KEY", "").strip(),
        llm_model=os.getenv("LLM_MODEL", "deepseek-chat").strip(),
        llm_timeout_seconds=int(os.getenv("LLM_TIMEOUT_SECONDS", "180")),
        roi_site_url=os.getenv(
            "ROI_SITE_URL", "https://njxshr.github.io/traffic-ai-roi/"
        ).strip(),
        web_host=os.getenv("WEB_HOST", "127.0.0.1").strip() or "127.0.0.1",
        web_port=int(os.getenv("WEB_PORT", "8000")),
    )


def load_product_knowledge() -> str:
    """读取 WPS Comate 产品知识库文本。"""
    path = KNOWLEDGE_DIR / "products" / "wps_comate.md"
    return path.read_text(encoding="utf-8")


def load_regions() -> dict[str, dict[str, Any]]:
    """读取蒙黑吉辽四省交通场景特征。"""
    path = KNOWLEDGE_DIR / "regions" / "four_provinces.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return data.get("regions", {})


def load_topics() -> list[dict[str, Any]]:
    """读取预置 30 个 GEO 种子选题。"""
    path = KNOWLEDGE_DIR / "topics" / "seed_topics_30.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return data.get("topics", [])


def load_geo_rules() -> dict[str, Any]:
    """读取 GEO 评分与合规校验规则。"""
    path = KNOWLEDGE_DIR / "geo_rules.yaml"
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}
