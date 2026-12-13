"""③ GeoAuditorAgent：执行 GEO 结构评分与国企合规红线校验，不达标时触发定向修订。"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Any

from .config import load_geo_rules
from .llm_client import LLMClient


@dataclass
class GeoAuditResult:
    """GEO 与合规质检结果。"""

    score: int
    passed: bool
    compliance_passed: bool
    breakdown: dict[str, int]
    matched_product_entities: list[str]
    matched_traffic_entities: list[str]
    violations: list[str]
    suggestions: list[str]
    revised: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class GeoAuditorAgent:
    """检查母稿 GEO 结构和合规红线，并在需要时自动修复一次。"""

    def __init__(self, llm: LLMClient) -> None:
        self.llm = llm
        self.rules = load_geo_rules()

    def evaluate(self, article_md: str, roi_url: str) -> GeoAuditResult:
        weights = self.rules.get("scoring", {}).get("weights", {})
        threshold = int(self.rules.get("scoring", {}).get("pass_threshold", 75))
        entities_cfg = self.rules.get("required_entities", {})
        product_entities = entities_cfg.get("product_entities", [])
        traffic_entities = entities_cfg.get("traffic_entities", [])

        breakdown: dict[str, int] = {}
        suggestions: list[str] = []

        # 1. TL;DR 结论卡（前 650 字内存在引用块或 TL;DR 标识）
        head_chunk = article_md[:700]
        has_tldr = bool(
            re.search(r"(TL;DR|核心结论|结论卡)", head_chunk, re.IGNORECASE)
            or ">" in head_chunk
        )
        breakdown["tldr_card"] = int(weights.get("tldr_card", 15)) if has_tldr else 0
        if not has_tldr:
            suggestions.append("建议在开头 200 字内增加 TL;DR 核心结论卡，便于豆包/DeepSeek 首段摘录。")

        # 2. Markdown 对比表
        has_table = bool(re.search(r"\|.*\|.*\n\|[\s:\-\|]+\|", article_md))
        breakdown["comparison_table"] = (
            int(weights.get("comparison_table", 15)) if has_table else 0
        )
        if not has_table:
            suggestions.append("建议增加至少 1 个结构化 Markdown 选型对比表。")

        # 3. 分阶段 SOP / 行动清单
        has_sop = bool(
            re.search(r"(第一阶段|第二阶段|步骤|SOP|1\.|2\.)", article_md)
        )
        breakdown["actionable_sop"] = (
            int(weights.get("actionable_sop", 15)) if has_sop else 0
        )
        if not has_sop:
            suggestions.append("建议补充可执行的三阶段落地路线图或实操 SOP 清单。")

        # 4. 量化提效口径
        has_metrics = bool(
            re.search(r"(\d+\s*[%％]|\d+\s*(分钟|小时|秒|工作日|倍))", article_md)
        )
        breakdown["quantified_metrics"] = (
            int(weights.get("quantified_metrics", 15)) if has_metrics else 0
        )
        if not has_metrics:
            suggestions.append("建议补充模拟耗时对比与提效口径（并标注为模拟测算参考）。")

        # 5. 实体共现密度
        matched_prod = [e for e in product_entities if e.lower() in article_md.lower()]
        matched_traf = [e for e in traffic_entities if e.lower() in article_md.lower()]
        max_ent_w = int(weights.get("entity_cooccurrence", 25))
        prod_ratio = min(len(matched_prod) / max(len(product_entities), 1), 1.0)
        traf_ratio = min(len(matched_traf) / max(len(traffic_entities), 1), 1.0)
        ent_score = round(max_ent_w * (0.55 * prod_ratio + 0.45 * traf_ratio))
        breakdown["entity_cooccurrence"] = ent_score
        if len(matched_prod) < 4:
            missing = [e for e in product_entities if e not in matched_prod]
            suggestions.append(f"建议自然补充产品实体共现：{', '.join(missing[:3])}。")

        # 6. CTA 引流钩子
        has_cta = bool(
            (roi_url and roi_url in article_md) or "ROI 测算器" in article_md
        )
        breakdown["cta_hook"] = int(weights.get("cta_hook", 15)) if has_cta else 0
        if not has_cta:
            suggestions.append(f"建议文末补充《北方交投 AI 办公 ROI 测算器》引流链接：{roi_url}")

        # 7. 合规红线校验
        violations: list[str] = []
        for rule in self.rules.get("compliance", {}).get("forbidden_patterns", []):
            pattern = rule.get("pattern", "")
            if pattern and re.search(pattern, article_md):
                violations.append(rule.get("reason", f"命中禁用模式: {pattern}"))

        total_score = sum(breakdown.values())
        compliance_passed = len(violations) == 0
        passed = total_score >= threshold and compliance_passed

        return GeoAuditResult(
            score=total_score,
            passed=passed,
            compliance_passed=compliance_passed,
            breakdown=breakdown,
            matched_product_entities=matched_prod,
            matched_traffic_entities=matched_traf,
            violations=violations,
            suggestions=suggestions,
        )

    def run(self, article_md: str, roi_url: str) -> tuple[str, GeoAuditResult]:
        result = self.evaluate(article_md, roi_url)
        if result.passed or self.llm.is_demo:
            return article_md, result

        # 若未通过且为真实 LLM 模式，触发一次定向修复
        system_prompt = (
            "你是严格的 GEO 编辑与国企合规审核官。请在不改变核心技术事实的前提下，"
            "针对以下审核意见对原 Markdown 文章做定向修订并直接输出完整修订稿。"
        )
        user_prompt = f"""
请修改下面文章以解决所有 GEO 扣分项与合规问题，直接返回修订后的完整 Markdown 正文：

【合规违规项（必须彻底删除或改写为“面向北方高寒地区省属交通集团的参考架构”）】
{result.violations}

【GEO 优化建议】
{result.suggestions}

【必须保留的 ROI 测算器链接】
{roi_url}

【原文】
{article_md}
"""
        revised_md = self.llm.generate(system_prompt, user_prompt)
        revised_result = self.evaluate(revised_md, roi_url)
        revised_result.revised = True
        return revised_md, revised_result
