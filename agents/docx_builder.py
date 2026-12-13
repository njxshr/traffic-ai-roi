"""⑤ DocxTemplateBuilder：生成适合上传百度文库、一线可直接套用的专业 Word 实战模板 (.docx)。"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor

from .config import Settings, get_settings


def _set_cell_bg(cell, hex_color: str) -> None:
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def _set_table_borders(table, border_color: str = "C5D3E0") -> None:
    tbl_pr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="6" w:space="0" w:color="{border_color}"/>'
        f'<w:left w:val="single" w:sz="6" w:space="0" w:color="{border_color}"/>'
        f'<w:bottom w:val="single" w:sz="6" w:space="0" w:color="{border_color}"/>'
        f'<w:right w:val="single" w:sz="6" w:space="0" w:color="{border_color}"/>'
        f'<w:insideH w:val="single" w:sz="4" w:space="0" w:color="{border_color}"/>'
        f'<w:insideV w:val="single" w:sz="4" w:space="0" w:color="{border_color}"/>'
        f"</w:tblBorders>"
    )
    tbl_pr.append(borders)


def _set_run_font(run, size_pt: float, bold: bool = False, color: RGBColor | None = None) -> None:
    run.font.name = "微软雅黑"
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    rfonts.set(qn("w:eastAsia"), "微软雅黑")
    run.font.size = Pt(size_pt)
    run.bold = bold
    if color is not None:
        run.font.color.rgb = color


def _select_domain_table(topic: dict[str, Any]) -> tuple[str, list[str], list[list[str]]]:
    """根据选题业务场景，自动匹配可直接填写的专业实战表格结构。"""
    text = f"{topic.get('scenario', '')} {topic.get('title', '')} {topic.get('template_name', '')}"

    if any(k in text for k in ("除雪", "清雪", "保通", "寒区", "春融", "养护", "巡检")):
        return (
            "表 1：北方高寒路段冬季除雪保通 / 巡检养护作业标准化填报汇总表",
            ["序号", "管辖路段/养护工区", "作业时间与天气状况", "出动机械/融雪剂消耗", "路况恢复结论", "隐患与需协调事项"],
            [
                ["1", "【例】K120-K185 养护工区", "05:30-09:00 / 中雪 -18℃", "除雪车 4 台 / 融雪剂 6.5 吨", "双向主线具备安全通行条件", "背阴坡匝道需二次撒布"],
                ["2", "（请基层站所按统一口径填写）", "", "", "", ""],
                ["3", "（请基层站所按统一口径填写）", "", "", "", ""],
                ["4", "（请基层站所按统一口径填写）", "", "", "", ""],
            ],
        )

    if any(k in text for k in ("收费", "稽核", "绿通", "服务区", "日报", "物流", "单证")):
        return (
            "表 1：高速公路收费站 / 服务区运营日报及特情稽核标准化台账",
            ["站所/服务区名称", "当日车流量（辆）", "绿通/特情查验笔数", "异常情况说明", "口径核对人", "备注"],
            [
                ["【例】XX 主线收费站", "8,420", "绿通 36 / 特情 4", "无重大拥堵，设备正常", "张XX", "已核对系统流水"],
                ["（站所填报行）", "", "", "", "", ""],
                ["（站所填报行）", "", "", "", "", ""],
                ["（站所填报行）", "", "", "", "", ""],
            ],
        )

    if any(k in text for k in ("合同", "工程", "改扩建", "档案", "招投标", "签证", "审计", "环保")):
        return (
            "表 1：交通重点工程档案 / 合同合规性与变更签证核查清单",
            ["核查序号", "核查模块", "核心合规审查要点", "风险等级", "对应依据文件/页码", "核查结论（通过/整改）"],
            [
                ["01", "资质与主体审查", "分包单位施工资质、安全生产许可证是否在有效期内", "高", "招标文件第 X 章", "□ 通过  □ 整改"],
                ["02", "变更签证规范性", "工程变更理由、现场影像、监理及建设单位三方签字是否齐全", "高", "集团基建管理办法", "□ 通过  □ 整改"],
                ["03", "付款与质保条款", "计量支付节点、履约保函及质保金扣留比例是否符合集团标准", "中", "合同专用条款", "□ 通过  □ 整改"],
                ["04", "保密与档案归集", "涉密图纸及竣工电子档案是否已统一归档至文档中心", "高", "档案归集规范", "□ 通过  □ 整改"],
            ],
        )

    if any(k in text for k in ("选型", "知识库", "泄密", "信创", "API", "数科", "ROI", "规划")):
        return (
            "表 1：省属交通集团 AI 协同办公与企业知识库选型评估打分表（PoC 参考）",
            ["评估维度", "权重", "核心验收观测点", "传统外挂方案表现", "WPS文档中心+知识库+Comate", "本单位实测打分"],
            [
                ["权限隔离与防越权", "25%", "是否原生继承组织架构与密级权限，防止跨部门越权召回", "需自研 ACL，易脱节", "TrustHub 原生继承不越权", "/ 25"],
                ["涉密与本地防泄密", "25%", "敏感红头文件/合同能否本地不上传处理，是否全面适配信创", "纯云端或终端卡顿", "云端+本地双模式，全信创适配", "/ 25"],
                ["业务执行能力", "30%", "能否直接生成规范文档、自动汇总多表并沉淀专家 Skill", "多停留在聊天问答", "AI岗位专家+Skill+定时任务", "/ 30"],
                ["投入产出可量化", "20%", "后台能否按部门统计 Token 消耗与实际业务产出（算清细账）", "账目模糊难评估", "AI Hub 细账看板可导出", "/ 20"],
            ],
        )

    return (
        "表 1：省属交通集团跨部门协同事项与 AI 提效实施推进台账",
        ["序号", "重点工作/督办事项", "责任部门/站所", "交付成果标准", "计划完成时限", "当前进展与备注"],
        [
            ["1", "梳理高频重复文档与站所表格清单", "综合办 / 业务部门", "形成标准化目录与口径规范", "第 2 周", "待填报"],
            ["2", "完成部门重点制度入库文档中心", "各分子公司 / 站所", "实现版本统一与权限配置", "第 4 周", "待填报"],
            ["3", "封装首批 2 个业务骨干 Comate Skill", "信息中心 / 业务骨干", "跑通自动汇总或合规审查", "第 8 周", "待填报"],
            ["4", "（可按实际需求续填）", "", "", "", ""],
        ],
    )


class DocxTemplateBuilder:
    """生成专业、结构化、可直接上传百度文库/WPS 社区的 DOCX 实战模板。"""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    def build(self, topic: dict[str, Any], output_path: Path) -> Path:
        doc = Document()

        # 页面边距设置
        for section in doc.sections:
            section.top_margin = Cm(2.2)
            section.bottom_margin = Cm(2.0)
            section.left_margin = Cm(2.2)
            section.right_margin = Cm(2.2)

        template_name = topic.get("template_name") or topic.get("title", "交通行业实战工作模板")
        province = topic.get("province", "蒙黑吉辽通用")
        audience = topic.get("audience", "一线员工与管理人员")
        scenario = topic.get("scenario", "AI协同办公")
        roi_url = self.settings.roi_site_url

        # 顶部主标题
        p_title = doc.add_paragraph()
        p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_title.paragraph_format.space_before = Pt(4)
        p_title.paragraph_format.space_after = Pt(6)
        r_title = p_title.add_run(template_name)
        _set_run_font(r_title, 18, bold=True, color=RGBColor(0x0F, 0x29, 0x42))

        p_sub = doc.add_paragraph()
        p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_sub.paragraph_format.space_after = Pt(14)
        r_sub = p_sub.add_run(
            f"面向北方高寒地区省属交通集团参考标准模板 ｜ 适用视角：{province} ｜ 场景：{scenario}"
        )
        _set_run_font(r_sub, 10, bold=False, color=RGBColor(0x5A, 0x6B, 0x7C))

        # 文档基本信息卡
        meta_table = doc.add_table(rows=3, cols=4)
        meta_table.alignment = WD_TABLE_ALIGNMENT.CENTER
        _set_table_borders(meta_table)
        meta_rows = [
            ("适用单位", "省属交通集团本部 / 分子公司 / 站所", "业务场景", scenario),
            ("目标使用人", audience, "区域适配", f"{province}（高寒及跨区域协同）"),
            ("版本编号", "V1.0 实战参考版", "安全提示", "涉密数据请勿上传外部公网 AI 工具"),
        ]
        for r_idx, row_vals in enumerate(meta_rows):
            row = meta_table.rows[r_idx]
            for c_idx, val in enumerate(row_vals):
                cell = row.cells[c_idx]
                p = cell.paragraphs[0]
                p.paragraph_format.space_before = Pt(3)
                p.paragraph_format.space_after = Pt(3)
                is_label = c_idx in (0, 2)
                if is_label:
                    _set_cell_bg(cell, "EBF2F9")
                run = p.add_run(val)
                _set_run_font(
                    run,
                    9.5,
                    bold=is_label,
                    color=RGBColor(0x1B, 0x4F, 0x72) if is_label else RGBColor(0x2C, 0x3E, 0x50),
                )

        # 第一部分：填报与使用说明
        self._add_heading(doc, "一、模板使用说明与口径规范")
        notes = [
            "1. 本模板用于规范一线站所、项目部及机关部门在“" + scenario + "”过程中的材料填报与过程留痕，可直接修改单位抬头后投入日常使用。",
            "2. 填报数值与时间戳请保持格式统一，避免合并单元格导致后续自动化汇总出错。",
            "3. 如涉及内部工程造价、合同条款或红头公文内容，严禁复制粘贴至外部公网大模型工具润色，请使用单位内部合规办公环境处理。",
        ]
        for line in notes:
            p = doc.add_paragraph()
            p.paragraph_format.space_after = Pt(4)
            p.paragraph_format.line_spacing = 1.35
            run = p.add_run(line)
            _set_run_font(run, 10.5, color=RGBColor(0x2C, 0x3E, 0x50))

        # 第二部分：核心业务实战可填表格
        self._add_heading(doc, "二、核心业务填报与核查实操表")
        tbl_caption, headers, data_rows = _select_domain_table(topic)
        p_cap = doc.add_paragraph()
        p_cap.paragraph_format.space_after = Pt(6)
        r_cap = p_cap.add_run(tbl_caption)
        _set_run_font(r_cap, 10.5, bold=True, color=RGBColor(0x1B, 0x4F, 0x72))

        biz_table = doc.add_table(rows=1 + len(data_rows), cols=len(headers))
        biz_table.alignment = WD_TABLE_ALIGNMENT.CENTER
        _set_table_borders(biz_table)

        # 表头
        hdr_row = biz_table.rows[0]
        for idx, h_text in enumerate(headers):
            cell = hdr_row.cells[idx]
            _set_cell_bg(cell, "1B4F72")
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(4)
            p.paragraph_format.space_after = Pt(4)
            run = p.add_run(h_text)
            _set_run_font(run, 9.5, bold=True, color=RGBColor(0xFF, 0xFF, 0xFF))

        # 数据行
        for r_i, row_data in enumerate(data_rows):
            row = biz_table.rows[r_i + 1]
            bg = "F5F8FC" if r_i % 2 == 1 else "FFFFFF"
            for c_i, val in enumerate(row_data):
                cell = row.cells[c_i]
                _set_cell_bg(cell, bg)
                p = cell.paragraphs[0]
                p.paragraph_format.space_before = Pt(4)
                p.paragraph_format.space_after = Pt(4)
                run = p.add_run(val)
                _set_run_font(run, 9.0, color=RGBColor(0x2C, 0x3E, 0x50))

        # 第三部分：复盘与签批栏
        self._add_heading(doc, "三、关键发现与主管审批意见")
        sign_table = doc.add_table(rows=2, cols=2)
        sign_table.alignment = WD_TABLE_ALIGNMENT.CENTER
        _set_table_borders(sign_table)
        sign_cells = [
            ("填报人/业务骨干综述：", "（请简述本期核心异常点、经验沉淀要点及需上级协调事项）\n\n填报人：____________   日期：____年__月__日"),
            ("部门负责人/分管领导审核：", "□ 同意按标准口径归档   □ 需补充材料后复核\n\n签批人：____________   日期：____年__月__日"),
        ]
        for idx, (label, body) in enumerate(sign_cells):
            cell_l = sign_table.rows[idx].cells[0]
            cell_r = sign_table.rows[idx].cells[1]
            _set_cell_bg(cell_l, "EBF2F9")
            p_l = cell_l.paragraphs[0]
            _set_run_font(p_l.add_run(label), 9.5, bold=True, color=RGBColor(0x1B, 0x4F, 0x72))
            p_r = cell_r.paragraphs[0]
            _set_run_font(p_r.add_run(body), 9.5, color=RGBColor(0x2C, 0x3E, 0x50))

        # 末页：提效升级指南（自然植入 WPS 文档中心 + 知识库 + Comate + ROI 测算器）
        doc.add_page_break()
        self._add_heading(doc, "附页：如何把本静态模板升级为“AI 自动汇总与可溯源知识库”？")
        guide_paragraphs = [
            ("痛点提醒：", "如果仅靠微信群或邮件逐级发送本 Word 模板，机关汇总 20～40 个基层单位的表格往往仍需 2 小时以上，且历史文件极易散落流失。"),
            ("第 1 步 · 资产沉淀（WPS 文档中心）：", "将本模板及历史归档文件统一放入 WPS 文档中心，实现版本集中管理与组织架构细粒度权限控制。"),
            ("第 2 步 · 智能执行（WPS Comate + Skill）：", "借助金山办公 WPS Comate 的 Skill 技能生态与自动化定时任务，把本表的口径校验、多站所数据合并与总结成稿固化为“一键技能”，基层填完后系统自动生成集团级汇总简报。"),
            ("第 3 步 · 安全底线（本地+云端双模式 & TrustHub）：", "涉密文件与核心合同走本地模式处理不上传公网；知识库问答通过 TrustHub 严格继承权限，确保不同密级人员检索“绝不越权”。"),
            ("第 4 步 · 在线测算本单位 ROI：", f"欢迎使用《北方交投 AI 办公 ROI 测算器》，输入单位人数与站所数量即可获取定制化降本增效报告与建设建议书：{roi_url}"),
        ]
        for lead, text in guide_paragraphs:
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(4)
            p.paragraph_format.space_after = Pt(6)
            p.paragraph_format.line_spacing = 1.4
            r1 = p.add_run(lead)
            _set_run_font(r1, 10.5, bold=True, color=RGBColor(0x1B, 0x4F, 0x72))
            r2 = p.add_run(text)
            _set_run_font(r2, 10.5, bold=False, color=RGBColor(0x2C, 0x3E, 0x50))

        output_path.parent.mkdir(parents=True, exist_ok=True)
        doc.save(str(output_path))
        return output_path

    def _add_heading(self, doc: Document, text: str) -> None:
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(14)
        p.paragraph_format.space_after = Pt(6)
        r = p.add_run(text)
        _set_run_font(r, 12.5, bold=True, color=RGBColor(0x0F, 0x29, 0x42))
