# -*- coding: utf-8 -*-
"""跨平台公共工具：配置加载、HTTP、UTF-8 输出。"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, Optional

# 强制 UTF-8 输出，避免 Windows GBK 控制台乱码与异常
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config.json"
EXAMPLE_PATH = ROOT / "config.example.json"

DEFAULT_CONFIG: Dict[str, Any] = {
    "pansou_url": "http://localhost:8888",
    "pansou_token": "",
    "magnet_url": "https://clg.clgapp4.xyz",
    "proxy": "",
    "proxy_required": False,
}


def load_config() -> Dict[str, Any]:
    """加载 config.json；不存在则尝试拷贝 config.example.json，再不行返回默认。"""
    cfg = dict(DEFAULT_CONFIG)
    if CONFIG_PATH.exists():
        try:
            cfg.update(json.loads(CONFIG_PATH.read_text(encoding="utf-8")))
        except Exception:
            pass
    elif EXAMPLE_PATH.exists():
        try:
            cfg.update(json.loads(EXAMPLE_PATH.read_text(encoding="utf-8")))
        except Exception:
            pass
    return cfg


def save_config(cfg: Dict[str, Any]) -> None:
    CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")


def resolve(arg_value: Optional[str], env_keys, cfg_key: str, cfg: Dict[str, Any]) -> str:
    """按 命令行 > 环境变量 > 配置 > 默认 取值。"""
    if arg_value:
        return arg_value
    if isinstance(env_keys, str):
        env_keys = [env_keys]
    for k in env_keys:
        v = os.environ.get(k)
        if v:
            return v
    return str(cfg.get(cfg_key, "") or "")


def proxy_for_requests(proxy: str) -> Optional[Dict[str, str]]:
    """把单个 proxy URL 拼成 requests/httpx 兼容的字典。"""
    if not proxy:
        return None
    return {"http": proxy, "https": proxy}


def import_or_install(packages):
    """运行时尝试 import；失败则返回缺失列表，由调用方决定是否 pip install。"""
    missing = []
    for spec, mod in packages:
        try:
            __import__(mod)
        except Exception:
            missing.append(spec)
    return missing


def pip_install(packages, index_url: str = "") -> tuple[bool, str]:
    import subprocess
    cmd = [sys.executable, "-m", "pip", "install", "--user"] + list(packages)
    if index_url:
        cmd += ["-i", index_url]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
        ok = proc.returncode == 0
        return ok, (proc.stdout + proc.stderr)[-2000:]
    except Exception as e:
        return False, str(e)
