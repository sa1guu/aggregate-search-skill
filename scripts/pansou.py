# -*- coding: utf-8 -*-
"""PanSou 客户端：仅依赖标准库（urllib），跨平台。"""
from __future__ import annotations

import json
import urllib.parse
import urllib.request
from typing import Any, Dict, Optional


def _request(url: str, method: str = "GET", payload: Optional[dict] = None,
             token: str = "", timeout: int = 60) -> Dict[str, Any]:
    headers = {"Content-Type": "application/json; charset=utf-8", "User-Agent": "aggregate-search/1.0"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = resp.read().decode("utf-8", errors="replace")
    return json.loads(body) if body.strip() else {}


def health(base_url: str, token: str = "", timeout: int = 8) -> Dict[str, Any]:
    return _request(base_url.rstrip("/") + "/api/health", token=token, timeout=timeout)


def search(base_url: str, kw: str, *, channels=None, plugins=None, cloud_types=None,
           src: str = "all", res: str = "merge", refresh: bool = False,
           include=None, exclude=None, ext: Optional[dict] = None,
           token: str = "", timeout: int = 60) -> Dict[str, Any]:
    payload: Dict[str, Any] = {"kw": kw, "res": res, "src": src}
    if channels:
        payload["channels"] = channels
    if plugins:
        payload["plugins"] = plugins
    if cloud_types:
        payload["cloud_types"] = cloud_types
    if refresh:
        payload["refresh"] = True
    flt = {}
    if include:
        flt["include"] = include
    if exclude:
        flt["exclude"] = exclude
    if flt:
        payload["filter"] = flt
    if ext:
        payload["ext"] = ext
    return _request(base_url.rstrip("/") + "/api/search", method="POST", payload=payload,
                    token=token, timeout=timeout)
