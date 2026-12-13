"""统一大模型调用层：支持本地 Gemini CLI、Kimi CLI、OpenAI 兼容 API 与 Demo 演示引擎。"""

from __future__ import annotations

import shutil
import subprocess
from typing import Any

import httpx

from .config import Settings, get_settings


class LLMProviderError(RuntimeError):
    """模型调用失败或未认证异常，携带可操作的中文提示。"""


def _probe_binary_version(binary_name: str) -> tuple[bool, str | None, str]:
    """检测本机 CLI 工具是否存在及其版本输出。"""
    resolved = shutil.which(binary_name)
    if not resolved:
        return False, None, "未在 PATH 中检测到可执行文件"
    try:
        proc = subprocess.run(
            [resolved, "--version"],
            capture_output=True,
            text=True,
            timeout=5,
            stdin=subprocess.DEVNULL,
        )
        ver = (proc.stdout or proc.stderr or "").strip().splitlines()
        return True, resolved, ver[0] if ver else "已安装"
    except Exception as exc:  # noqa: BLE001
        return True, resolved, f"已安装（读取版本异常: {exc}）"


def check_cli_status(settings: Settings | None = None) -> dict[str, Any]:
    """检测本地各模型引擎的安装与配置就绪情况。"""
    cfg = settings or get_settings()
    gem_ok, gem_path, gem_ver = _probe_binary_version(cfg.gemini_bin)
    kimi_ok, kimi_path, kimi_ver = _probe_binary_version(cfg.kimi_bin)
    api_ok = bool(cfg.llm_api_key)

    return {
        "default_provider": cfg.llm_provider,
        "providers": {
            "gemini-cli": {
                "installed": gem_ok,
                "path": gem_path,
                "version": gem_ver,
                "model": cfg.gemini_model or "CLI 默认模型",
                "hint": "如提示需浏览器登录，请在终端交互运行一次 `gemini` 完成授权后重试。",
            },
            "kimi-cli": {
                "installed": kimi_ok,
                "path": kimi_path,
                "version": kimi_ver,
                "model": cfg.kimi_model or "CLI 默认模型",
                "hint": "如提示 401 凭证失效，请在终端运行 `kimi login` 重新登录后重试。",
            },
            "openai-api": {
                "installed": api_ok,
                "base_url": cfg.llm_base_url,
                "model": cfg.llm_model,
                "hint": "在 .env 中填写 LLM_BASE_URL 与 LLM_API_KEY（兼容 DeepSeek/豆包/千问）。",
            },
            "demo": {
                "installed": True,
                "version": "Built-in GEO Engine",
                "hint": "无需登录与 API Key，结合行业知识库直接运行完整 5-Agent 流水线并生成 DOCX。",
            },
        },
    }


class LLMClient:
    """统一封装多后端文本生成客户端。"""

    def __init__(
        self,
        provider: str | None = None,
        settings: Settings | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.provider = (provider or self.settings.llm_provider).strip().lower()

    @property
    def is_demo(self) -> bool:
        return self.provider == "demo"

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        """按当前 provider 执行生成；demo 模式不在此直接拼接文本，由各 Agent 装配。"""
        if self.provider == "demo":
            return ""
        if self.provider == "gemini-cli":
            return self._call_gemini_cli(system_prompt, user_prompt)
        if self.provider == "kimi-cli":
            return self._call_kimi_cli(system_prompt, user_prompt)
        if self.provider == "openai-api":
            return self._call_openai_api(system_prompt, user_prompt)
        raise LLMProviderError(
            f"不支持的 LLM_PROVIDER={self.provider!r}，可选值：gemini-cli / kimi-cli / openai-api / demo"
        )

    def _combine_prompt(self, system_prompt: str, user_prompt: str) -> str:
        return (
            "=== 系统角色与约束 ===\n"
            f"{system_prompt.strip()}\n\n"
            "=== 任务指令 ===\n"
            f"{user_prompt.strip()}\n"
        )

    def _call_gemini_cli(self, system_prompt: str, user_prompt: str) -> str:
        resolved = shutil.which(self.settings.gemini_bin)
        if not resolved:
            raise LLMProviderError(
                f"未找到本地 Gemini CLI（{self.settings.gemini_bin}），请安装后重试或改用 kimi-cli / demo。"
            )
        cmd = [
            resolved,
            "--skip-trust",
            "-p",
            "请严格按照标准输入中的完整指令直接输出最终文本结果，不要调用任何工具，也不要输出多余开场白。",
            "-o",
            "text",
            "--approval-mode",
            "plan",
        ]
        if self.settings.gemini_model:
            cmd.extend(["-m", self.settings.gemini_model])

        full_prompt = self._combine_prompt(system_prompt, user_prompt)
        try:
            proc = subprocess.run(
                cmd,
                input=full_prompt,
                capture_output=True,
                text=True,
                timeout=self.settings.llm_timeout_seconds,
            )
        except subprocess.TimeoutExpired as exc:
            raise LLMProviderError(
                f"Gemini CLI 调用超时（>{self.settings.llm_timeout_seconds}s）。"
                "若本机尚未登录授权，请先在终端直接运行 `gemini` 完成一次登录，或临时切换 --provider demo。"
            ) from exc

        combined_out = f"{proc.stdout or ''}\n{proc.stderr or ''}".strip()
        auth_markers = (
            "Opening authentication page",
            "Do you want to continue?",
            "Please set an Auth method",
            "authentication",
        )
        if any(m in combined_out for m in auth_markers) and proc.returncode != 0:
            raise LLMProviderError(
                "本地 Gemini CLI 尚未完成登录认证。请在终端交互执行一次 `gemini` 完成浏览器授权后再使用，"
                "或改用 kimi-cli / demo 模式。"
            )
        if proc.returncode != 0 or not (proc.stdout or "").strip():
            snippet = combined_out[-500:] if combined_out else "无输出"
            raise LLMProviderError(
                f"Gemini CLI 执行失败（exit={proc.returncode}）：{snippet}"
            )
        return proc.stdout.strip()

    def _call_kimi_cli(self, system_prompt: str, user_prompt: str) -> str:
        resolved = shutil.which(self.settings.kimi_bin)
        if not resolved:
            raise LLMProviderError(
                f"未找到本地 Kimi CLI（{self.settings.kimi_bin}），请安装后重试或改用 gemini-cli / demo。"
            )
        cmd = [
            resolved,
            "--print",
            "--input-format",
            "text",
            "--output-format",
            "text",
            "--final-message-only",
            "--no-thinking",
        ]
        if self.settings.kimi_model:
            cmd.extend(["-m", self.settings.kimi_model])

        full_prompt = self._combine_prompt(system_prompt, user_prompt)
        try:
            proc = subprocess.run(
                cmd,
                input=full_prompt,
                capture_output=True,
                text=True,
                timeout=self.settings.llm_timeout_seconds,
            )
        except subprocess.TimeoutExpired as exc:
            raise LLMProviderError(
                f"Kimi CLI 调用超时（>{self.settings.llm_timeout_seconds}s），请检查网络或切换 demo 模式。"
            ) from exc

        combined_out = f"{proc.stdout or ''}\n{proc.stderr or ''}".strip()
        if "401" in combined_out or "invalid_authentication_error" in combined_out:
            raise LLMProviderError(
                "本地 Kimi CLI 凭证未登录或已过期（401）。请在终端运行 `kimi login` 完成登录后重试，"
                "或先使用 --provider demo 体验完整流程。"
            )
        if proc.returncode != 0 or not (proc.stdout or "").strip():
            snippet = combined_out[-500:] if combined_out else "无输出"
            raise LLMProviderError(
                f"Kimi CLI 执行失败（exit={proc.returncode}）：{snippet}"
            )
        return proc.stdout.strip()

    def _call_openai_api(self, system_prompt: str, user_prompt: str) -> str:
        if not self.settings.llm_api_key:
            raise LLMProviderError(
                "未配置 LLM_API_KEY。请在 .env 中填写 API Key，或选择 gemini-cli / kimi-cli / demo。"
            )
        url = self.settings.llm_base_url.rstrip("/") + "/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.settings.llm_api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.settings.llm_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.4,
        }
        try:
            with httpx.Client(timeout=self.settings.llm_timeout_seconds) as client:
                resp = client.post(url, headers=headers, json=payload)
                resp.raise_for_status()
                data = resp.json()
        except Exception as exc:  # noqa: BLE001
            raise LLMProviderError(f"OpenAI 兼容接口请求失败: {exc}") from exc

        choices = data.get("choices") or []
        if not choices:
            raise LLMProviderError(f"接口返回异常，未包含 choices: {data}")
        return choices[0]["message"]["content"].strip()
