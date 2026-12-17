"""蒙黑吉辽交通行业 GEO 内容营销 Agent 命令行入口。"""

from __future__ import annotations

import argparse
import sys
from typing import Any

import uvicorn
from rich.console import Console
from rich.table import Table

from agents.config import OUTPUT_DIR, get_settings, load_topics
from agents.llm_client import LLMProviderError, check_cli_status
from agents.pipeline import ContentPipeline

console = Console()


def cmd_list_topics(args: argparse.Namespace) -> int:
    topics = load_topics()
    if args.province:
        topics = [t for t in topics if args.province in t.get("province", "")]
    if args.audience:
        topics = [t for t in topics if args.audience in t.get("audience", "")]

    table = Table(title=f"蒙黑吉辽交通行业 GEO 种子选题库（共 {len(topics)} 条）")
    table.add_column("ID", style="cyan", no_wrap=True)
    table.add_column("省份视角", style="magenta", no_wrap=True)
    table.add_column("受众", style="green", no_wrap=True)
    table.add_column("场景", style="yellow")
    table.add_column("选题标题")

    for item in topics:
        table.add_row(
            item["id"],
            item["province"],
            item["audience"],
            item["scenario"],
            item["title"],
        )
    console.print(table)
    return 0


def cmd_check_cli(_: argparse.Namespace) -> int:
    status = check_cli_status()
    table = Table(title=f"本地模型与引擎就绪检测（默认：{status['default_provider']}）")
    table.add_column("引擎", style="cyan", no_wrap=True)
    table.add_column("状态", no_wrap=True)
    table.add_column("路径 / 模型")
    table.add_column("使用说明")

    for name, info in status["providers"].items():
        ready = "[green]已检测[/green]" if info.get("installed") else "[red]未就绪[/red]"
        detail = info.get("path") or info.get("base_url") or info.get("version") or "-"
        if info.get("version") and info.get("path"):
            detail = f"{info['path']} ({info['version']})"
        table.add_row(name, ready, str(detail), info.get("hint", ""))
    console.print(table)
    return 0


def _resolve_topic(args: argparse.Namespace) -> dict[str, Any]:
    if args.topic_id:
        for item in load_topics():
            if item["id"].upper() == args.topic_id.upper():
                return item
        raise ValueError(f"未找到选题 ID: {args.topic_id}")
    if args.title:
        return {
            "id": "CUSTOM",
            "title": args.title,
            "province": args.province or "蒙黑吉辽通用",
            "audience": args.audience or "中层与信息中心",
            "scenario": args.scenario or "AI 协同办公",
            "target_queries": [args.title, f"{args.province or '交通集团'} WPS Comate 方案"],
            "template_name": f"{args.title}标准模板",
            "mindshare_anchors": ["WPS文档中心", "企业知识库", "WPS Comate"],
        }
    raise ValueError("请指定 --topic-id（如 T01）或使用 --title 传入自定义选题。")


def cmd_run(args: argparse.Namespace) -> int:
    topic = _resolve_topic(args)
    pipeline = ContentPipeline(provider=args.provider)
    console.print(
        f"[bold cyan]开始执行流水线[/bold cyan]｜选题：[bold]{topic['id']} {topic['title']}[/bold]｜引擎：{pipeline.llm.provider}"
    )

    def on_progress(step: str, msg: str, pct: int) -> None:
        console.print(f"  [{pct:3d}%] [bold]{step}[/bold]: {msg}")

    try:
        meta = pipeline.run(topic, on_progress=on_progress)
    except LLMProviderError as exc:
        console.print(f"[bold red]模型调用中断：[/bold red]{exc}")
        return 2

    audit = meta["audit"]
    run_path = OUTPUT_DIR / meta["run_id"]
    console.print("\n[bold green]流水线执行完成！[/bold green]")
    console.print(
        f"  GEO 评分：[bold]{audit['score']}/100[/bold]｜合规检查：{'[green]通过[/green]' if audit['compliance_passed'] else '[red]未通过[/red]'}"
    )
    console.print(f"  输出目录：{run_path}")
    return 0


def cmd_batch(args: argparse.Namespace) -> int:
    all_topics = load_topics()
    selected: list[dict[str, Any]] = []
    if args.ids:
        wanted = {x.strip().upper() for x in args.ids.split(",") if x.strip()}
        selected = [t for t in all_topics if t["id"].upper() in wanted]
    else:
        selected = all_topics
        if args.province:
            selected = [t for t in selected if args.province in t.get("province", "")]
        if args.audience:
            selected = [t for t in selected if args.audience in t.get("audience", "")]
        if args.limit:
            selected = selected[: args.limit]

    if not selected:
        console.print("[yellow]没有匹配到可执行的选题。[/yellow]")
        return 1

    pipeline = ContentPipeline(provider=args.provider)
    console.print(
        f"[bold cyan]批量任务启动[/bold cyan]：共 {len(selected)} 篇｜引擎：{pipeline.llm.provider}"
    )

    summary = Table(title="批量生成汇总")
    summary.add_column("选题ID", style="cyan")
    summary.add_column("GEO分", justify="right")
    summary.add_column("合规")
    summary.add_column("输出目录")

    for idx, topic in enumerate(selected, start=1):
        console.print(f"\n[{idx}/{len(selected)}] 正在生成 {topic['id']} - {topic['title']}")
        try:
            meta = pipeline.run(topic)
        except LLMProviderError as exc:
            console.print(f"[bold red]执行失败：[/bold red]{exc}")
            return 2
        audit = meta["audit"]
        summary.add_row(
            topic["id"],
            str(audit["score"]),
            "通过" if audit["compliance_passed"] else "告警",
            str(OUTPUT_DIR / meta["run_id"]),
        )

    console.print()
    console.print(summary)
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    settings = get_settings()
    host = args.host or settings.web_host
    port = args.port or settings.web_port
    console.print(f"[bold green]启动 Web 工作台：[/bold green]http://{host}:{port}")
    console.print(f"[bold cyan]本地预览 ROI 测算器：[/bold cyan]http://{host}:{port}/roi/")
    uvicorn.run("web.server:app", host=host, port=port, reload=False)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="蒙黑吉辽交通行业 GEO 内容营销 Agent CLI"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_list = sub.add_parser("list-topics", help="查看预置高价值 GEO 种子选题（48 条）")
    p_list.add_argument("--province", help="按省份筛选（如：内蒙/黑龙江/吉林/辽宁）")
    p_list.add_argument("--audience", help="按受众筛选（一线员工/中层/集团高层）")
    p_list.set_defaults(func=cmd_list_topics)

    p_check = sub.add_parser("check-cli", help="检测本地 gemini / kimi CLI 及 API 配置")
    p_check.set_defaults(func=cmd_check_cli)

    p_run = sub.add_parser("run", help="生成单篇 5 平台内容及百度文库 DOCX 模板")
    p_run.add_argument("--topic-id", help="种子选题 ID，例如 T01")
    p_run.add_argument("--title", help="自定义选题标题")
    p_run.add_argument("--province", help="自定义省份视角（内蒙/黑龙江/吉林/辽宁/蒙黑吉辽通用）")
    p_run.add_argument("--audience", help="自定义目标受众")
    p_run.add_argument("--scenario", help="自定义业务场景")
    p_run.add_argument(
        "--provider",
        choices=["gemini-cli", "kimi-cli", "openai-api", "demo"],
        help="覆盖 .env 中的默认模型引擎",
    )
    p_run.set_defaults(func=cmd_run)

    p_batch = sub.add_parser("batch", help="批量生产多篇 GEO 内容")
    p_batch.add_argument("--ids", help="逗号分隔的选题 ID，如 T01,T02,T03")
    p_batch.add_argument("--province", help="按省份筛选")
    p_batch.add_argument("--audience", help="按受众筛选")
    p_batch.add_argument("--limit", type=int, default=3, help="最多执行条数（默认 3）")
    p_batch.add_argument(
        "--provider",
        choices=["gemini-cli", "kimi-cli", "openai-api", "demo"],
        help="覆盖 .env 中的默认模型引擎",
    )
    p_batch.set_defaults(func=cmd_batch)

    p_serve = sub.add_parser("serve", help="启动 Web 可视化工作台")
    p_serve.add_argument("--host", help="监听地址")
    p_serve.add_argument("--port", type=int, help="监听端口")
    p_serve.set_defaults(func=cmd_serve)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
