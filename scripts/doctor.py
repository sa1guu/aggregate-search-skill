# -*- coding: utf-8 -*-
"""一键体检：依赖、PanSou 服务、磁力站、whatslink 直连可达性，结果写入 config.json。"""
from __future__ import annotations

import json
import platform
import shutil
import sys
import urllib.error
import urllib.request
from pathlib import Path

from common import (
    CONFIG_PATH,
    EXAMPLE_PATH,
    DEFAULT_CONFIG,
    load_config,
    save_config,
    import_or_install,
    pip_install,
)

REQUIRED = [
    ("httpx[socks]", "httpx"),
    ("beautifulsoup4", "bs4"),
    ("lxml", "lxml"),
    ("Pillow", "PIL"),
]

CN_MIRRORS = [
    "",  # 默认
    "https://pypi.tuna.tsinghua.edu.cn/simple",
    "https://mirrors.aliyun.com/pypi/simple/",
    "https://pypi.mirrors.ustc.edu.cn/simple/",
]

PANSOU_CANDIDATES = [
    "http://localhost:8888",
    "http://127.0.0.1:8888",
    "http://host.docker.internal:8888",
]

DEFAULT_MAGNET = "https://clg.clgapp4.xyz"
WHATSLINK_API = "https://whatslink.info/api/v1/link?url=magnet:?xt=urn:btih:0000000000000000000000000000000000000000"


def step(title: str):
    print(f"\n[{title}]")


def http_ok(url: str, timeout: int = 6) -> bool:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "aggregate-search-doctor/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status < 500
    except urllib.error.HTTPError as e:
        return 200 <= e.code < 500  # 4xx 也算可达
    except Exception:
        return False


def check_python() -> bool:
    step("Python")
    ok = sys.version_info >= (3, 8)
    print(f"  版本: {platform.python_version()}  系统: {platform.platform()}  {'OK' if ok else 'FAIL: 需要 ≥ 3.8'}")
    return ok


def check_deps() -> bool:
    step("依赖库")
    missing = import_or_install(REQUIRED)
    if not missing:
        print("  全部已安装 ✓")
        return True
    print(f"  缺失: {missing}，尝试安装…")
    for mirror in CN_MIRRORS:
        ok, log = pip_install(missing, index_url=mirror)
        tag = mirror or "默认源"
        if ok:
            print(f"  通过 {tag} 安装成功 ✓")
            return True
        print(f"  {tag} 安装失败，换下一个源")
    print("  所有源都失败，请手动: pip install " + " ".join(missing))
    return False


def detect_pansou(cfg) -> str:
    step("PanSou 服务")
    candidates = []
    if cfg.get("pansou_url"):
        candidates.append(cfg["pansou_url"])
    candidates += [u for u in PANSOU_CANDIDATES if u not in candidates]
    for url in candidates:
        if http_ok(url.rstrip("/") + "/api/health", timeout=4):
            print(f"  锁定: {url}")
            return url
        print(f"  ✗ {url} 不可达")
    print("  未找到可用 PanSou，建议用 Docker 启动:")
    print("    docker run -d --name pansou --restart=unless-stopped -p 8888:8888 ghcr.io/fish2018/pansou:latest")
    print("  国内可用镜像源:")
    print("    docker pull ghcr.nju.edu.cn/fish2018/pansou:latest && docker tag ghcr.nju.edu.cn/fish2018/pansou:latest ghcr.io/fish2018/pansou:latest")
    return cfg.get("pansou_url") or PANSOU_CANDIDATES[0]


def detect_magnet(cfg) -> str:
    step("磁力狗站点")
    target = cfg.get("magnet_url") or DEFAULT_MAGNET
    if http_ok(target, timeout=6):
        print(f"  可达: {target}")
        return target
    print(f"  ✗ {target} 不可达。访问 https://ciligoufabuye3.xyz 取最新域名后写入 config.json -> magnet_url")
    return target


def detect_whatslink(cfg) -> bool:
    step("whatslink 直连")
    if http_ok(WHATSLINK_API, timeout=6):
        print("  直连成功，无需代理 ✓")
        return False
    proxy = cfg.get("proxy") or ""
    if proxy:
        print(f"  直连失败，但 config.json 已设代理 {proxy}（不再自动启动代理）")
        return True
    print("  直连失败：常见于国内网络。\n  请在 config.json 中填写 proxy（例：\"proxy\": \"socks5://127.0.0.1:7890\"），doctor 不会替你启动代理软件。")
    return True


def ensure_config() -> dict:
    if not CONFIG_PATH.exists():
        if EXAMPLE_PATH.exists():
            shutil.copyfile(EXAMPLE_PATH, CONFIG_PATH)
        else:
            CONFIG_PATH.write_text(json.dumps(DEFAULT_CONFIG, ensure_ascii=False, indent=2),
                                   encoding="utf-8")
    return load_config()


def main():
    print("=" * 50)
    print("Aggregate Search · Doctor")
    print("=" * 50)
    if not check_python():
        sys.exit(1)
    deps_ok = check_deps()
    cfg = ensure_config()
    cfg["pansou_url"] = detect_pansou(cfg)
    cfg["magnet_url"] = detect_magnet(cfg)
    cfg["proxy_required"] = detect_whatslink(cfg)
    save_config(cfg)
    step("写入配置")
    print(f"  {CONFIG_PATH}")
    print("\n下一步：")
    print("  python scripts/aggregate.py --kw 关键词")
    if cfg["proxy_required"] and not cfg.get("proxy"):
        print("  ⚠️ 预览磁力前请先在 config.json 写入 proxy（仅国内用户需要）")
    if not deps_ok:
        print("  ⚠️ 依赖未全部就绪，磁力源可能失败")


if __name__ == "__main__":
    main()
