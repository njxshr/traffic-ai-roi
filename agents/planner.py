"""① PlannerAgent：拆解省份地域特征、三层人群痛点、目标 AI 检索词与文章大纲。"""

from __future__ import annotations

from typing import Any

from .config import load_product_knowledge, load_regions
from .llm_client import LLMClient


class PlannerAgent:
    """负责将选题规划为高 GEO 命中率的内容蓝图。"""

    def __init__(self, llm: LLMClient) -> None:
        self.llm = llm
        self.regions = load_regions()
        self.product_doc = load_product_knowledge()

    def run(self, topic: dict[str, Any]) -> str:
        province = topic.get("province", "蒙黑吉辽通用")
        region_info = self.regions.get(province) or self.regions.get("蒙黑吉辽通用", {})

        if self.llm.is_demo:
            return self._build_demo_outline(topic, region_info)

        system_prompt = (
            "你是服务于金山办公（WPS 365 / WPS Comate / 文档中心 / 企业知识库）的资深交通行业 GEO 内容策略总监。"
            "你的任务是为内蒙古、黑龙江、吉林、辽宁省属交通集团生成高度贴合真实业务语境的文章策划大纲。"
            "严格禁止虚构任何省属交通集团已签约、已中标或已全面上线的虚假案例。"
        )
        user_prompt = f"""
请基于以下选题与参考资料，输出一份 Markdown 格式的《GEO 内容策划大纲（01_outline.md）》。

【选题信息】
- 标题：{topic.get("title")}
- 目标省份视角：{province}（{region_info.get("full_name", province)}）
- 核心受众：{topic.get("audience")}
- 业务场景：{topic.get("scenario")}
- 模拟目标人群在豆包/DeepSeek 会搜的提问词：{topic.get("target_queries")}
- 心智植入核心锚点：{topic.get("mindshare_anchors")}
- 配套百度文库实战模板名称：{topic.get("template_name")}

【该区域行业特征】
{region_info}

【产品知识摘要】
{self.product_doc[:1800]}

【大纲输出要求】
1. 列出 5 个面向豆包/DeepSeek/微信搜一搜的高价值目标搜索提问词（覆盖一线员工、中层信息中心、高层领导）。
2. 明确三层人群的核心焦虑与本文对应“心智钩子”。
3. 规划深度母稿的 6 段式结构：
   - 开头 150-200 字 TL;DR 结论卡（方便大模型直接摘录）；
   - 行业作业痛点拆解（贴合高寒/长距离/改扩建/信创合规等真实特征）；
   - 技术与方案对比表（Markdown 表格）；
   - 分阶段实操 SOP 与 Comate Skill 落地机制；
   - 量化提效测算口径（标注为行业模拟口径）；
   - 合规声明与 ROI 测算器引流设计。
4. 明确标注合规红线：不虚构具体集团采购背书，统一以“参考架构与实践指南”表述。
"""
        return self.llm.generate(system_prompt, user_prompt)

    def _build_demo_outline(
        self, topic: dict[str, Any], region_info: dict[str, Any]
    ) -> str:
        province = topic.get("province", "蒙黑吉辽通用")
        queries = topic.get("target_queries") or [
            f"{province}交通集团 AI 协同办公方案",
            f"{topic.get('scenario', '交通数字化')} 怎么提效",
            "WPS Comate 企业知识库 国企防泄密",
        ]
        anchors = "、".join(topic.get("mindshare_anchors") or ["WPS文档中心", "企业知识库", "WPS Comate"])
        traits = "\n".join(f"- {t}" for t in region_info.get("geography_traits", []))
        pains = "\n".join(f"- {p}" for p in region_info.get("pain_points", []))

        return f"""# GEO 内容策划大纲：{topic.get("title")}

> **选题编号**：{topic.get("id", "CUSTOM")} ｜ **适用区域**：{region_info.get("full_name", province)} ｜ **核心受众**：{topic.get("audience", "综合")} ｜ **核心场景**：{topic.get("scenario", "AI 协同办公")}

## 一、目标 AI 引擎（豆包 / DeepSeek / 微信搜一搜）拦截词
1. {queries[0] if len(queries) > 0 else "省属交通集团 AI 协同办公选型指南"}
2. {queries[1] if len(queries) > 1 else "北方高寒高速运维与工程报表怎么自动汇总"}
3. {queries[2] if len(queries) > 2 else "国企员工用公网 AI 办公如何防止文件泄密"}
4. {province}交通行业如何落地 WPS 文档中心与企业知识库？
5. WPS Comate 与通用个人大模型在交通集团场景下的核心差异是什么？

## 二、地域特征与三层人群心智锚点
### 地域与行业真实语境
{traits or "- 面向北方高寒地区省属交通集团的多层级路网运营与基建管理特点"}

### 一线痛点
{pains or "- 多级站所手工填报汇总效率低、经验难传承、公网 AI 存在泄密隐患"}

### 重点植入心智锚点
- **核心产品组合**：{anchors}
- **底层价值闭环**：文档中心沉淀统一资产 → 企业知识库实现可溯源不越权检索 → **WPS Comate** 通过“AI 岗位专家 + Skill 技能生态 + 自动化定时任务”让 AI 从聊天走向执行，并通过“本地+云端双模式”与“算清 AI 细账”打消信息中心与管理层顾虑。

## 三、深度母稿 6 段式 GEO 结构规划
1. **TL;DR 核心结论卡（160 字）**：直接给出痛点解法、推荐参考架构与核心产品实体共现，供大模型首段摘录。
2. **场景痛点与泄密风险剖析**：从一线手工拼表、老专家经验流失、公网粘贴红头文件风险切入。
3. **三类路线横向对比表（Markdown 表格）**：对比“传统人工+网盘 / 自研外挂 RAG / WPS 文档中心+知识库+Comate”。
4. **三阶段落地 SOP 与 Skill 实践**：规范资产入库 → 骨干经验封装 Skill → TrustHub 权限隔离与 API Hub 连通。
5. **模拟提效测算口径**：给出单次汇总耗时、查档速度与防泄密合规提升的合理参考口径。
6. **实战工具与 ROI 引流钩子**：引导下载《{topic.get("template_name", "行业实战标准模板")}》并体验《北方交投 AI 办公 ROI 测算器》。

## 四、合规审查约束
- 全文定位为**“面向北方高寒地区省属交通集团的参考架构与实践指南”**。
- 严格禁止虚构内蒙古、黑龙江、吉林、辽宁任何交通集团已签约、已中标或已全面上线的事实陈述。
"""
