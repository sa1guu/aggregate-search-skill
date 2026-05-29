# -*- coding: utf-8 -*-
"""磁力狗搜索 + whatslink 预览。
依赖：httpx[socks], beautifulsoup4, lxml（doctor 可帮装）。
"""
from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
import urllib.parse
from typing import Any, Dict, List, Optional

from common import load_config, resolve, proxy_for_requests  # noqa: F401

try:
    import httpx
except ImportError:
    print(json.dumps({"success": False, "error": "缺少 httpx，请先运行 doctor.py 或 pip install 'httpx[socks]'"}, ensure_ascii=False))
    sys.exit(2)

try:
    from bs4 import BeautifulSoup
except ImportError:
    print(json.dumps({"success": False, "error": "缺少 beautifulsoup4，请先运行 doctor.py"}, ensure_ascii=False))
    sys.exit(2)

DEFAULT_SEARCH_PATH = "/cllj.php"
DEFAULT_TIMEOUT = 20
CAPTCHA_COOKIES = {"sssfwz": "qwsdsddsdsdse"}
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Linux; Android 10) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9",
}
SORT_MAPPING = {"relevance": "", "hot": "hot", "time": "time", "length": "length"}


def get_full_url(base_url: str, relative_url: str) -> str:
    if relative_url.startswith("http"):
        return relative_url
    if relative_url.startswith("./"):
        return f"{base_url}/{relative_url[2:]}"
    if relative_url.startswith("/"):
        return f"{base_url}{relative_url}"
    return f"{base_url}/{relative_url}"


async def search_magnets(keyword: str, sort: str, base_url: str, max_results: int,
                         timeout: int) -> Dict[str, Any]:
    headers = {**HEADERS, "Origin": base_url, "Referer": base_url}
    async with httpx.AsyncClient(headers=headers, cookies=CAPTCHA_COOKIES, timeout=timeout,
                                 follow_redirects=False, verify=False) as client:
        try:
            url = f"{base_url}{DEFAULT_SEARCH_PATH}?name={urllib.parse.quote(keyword)}"
            if sort:
                url += f"&sort={sort}"
            resp = await client.get(url)
            soup = BeautifulSoup(resp.text, "lxml")
            container = soup.find("ul", id="Search_list_wrapper")
            if not container:
                return {"success": True, "count": 0, "results": [], "message": "未找到搜索结果"}
            details = []
            seen = set()
            for idx, li in enumerate(container.find_all("li")):
                if idx >= max_results:
                    break
                if li.find("ul", class_="pagination"):
                    continue
                form = li.find("form", action=re.compile(r"xq\.php"))
                if not form:
                    continue
                key_input = form.find("input", attrs={"name": "key"})
                if not key_input:
                    continue
                key = (key_input.get("value") or "").strip()
                if not key or key in seen:
                    continue
                seen.add(key)
                title_tag = form.find("a")
                title = title_tag.text.strip() if title_tag else f"结果{idx+1}"
                size_match = re.search(r"文件大小：([0-9.]+ [GMK]B)", li.text)
                time_match = re.search(r"创建时间：(\d{4}-\d{2}-\d{2})", li.text)
                details.append({
                    "url": get_full_url(base_url, "/xq.php"),
                    "key": key,
                    "title": title,
                    "size": size_match.group(1).strip() if size_match else "未知大小",
                    "create_time": time_match.group(1).strip() if time_match else "未知时间",
                })

            results: List[Dict[str, Any]] = []
            for item in details:
                try:
                    detail = await client.post(item["url"], data={"key": item["key"]})
                    detail_html = detail.text
                    soup2 = BeautifulSoup(detail_html, "lxml")
                    magnet = None
                    a = soup2.find("a", href=re.compile(r"magnet:\?xt=urn:btih:"))
                    if a and a.get("href"):
                        magnet = a["href"].strip()
                    if not magnet:
                        m = re.search(r"magnet:\?xt=urn:btih:[a-fA-F0-9]{40,}[^\"']*", detail_html)
                        if m:
                            magnet = m.group().strip()
                    if not magnet:
                        continue
                    results.append({"title": item["title"], "magnet_link": magnet,
                                    "size": item["size"], "create_time": item["create_time"]})
                except Exception:
                    continue
            return {"success": True, "count": len(results), "results": results}
        except Exception as e:
            return {"success": False, "error": f"搜索失败: {str(e)[:120]}"}


async def preview_whatslink(magnet: str, timeout: int = 30, proxy: str = "") -> Dict[str, Any]:
    """仅 whatslink。失败立即返回，不做任何回退。"""
    api = "https://whatslink.info/api/v1/link"
    client_kwargs: Dict[str, Any] = {"timeout": timeout, "follow_redirects": True,
                                     "headers": {"User-Agent": "Mozilla/5.0"}}
    if proxy:
        client_kwargs["proxy"] = proxy
    try:
        async with httpx.AsyncClient(**client_kwargs) as client:
            resp = await client.get(api, params={"url": magnet})
            if resp.status_code != 200:
                return {"success": False, "error": f"API 返回状态码 {resp.status_code}",
                        "hint": "若在国内首次使用，请在 config.json 设置 proxy 后重试"}
            data = resp.json()
    except Exception as e:
        return {"success": False, "error": f"请求失败: {str(e)[:200]}",
                "hint": "首次直连失败：请在 config.json 设置 proxy 后重试，或确认目标可达"}

    name = data.get("name")
    name = "" if name is None else str(name).strip()
    return {
        "success": True,
        "file_type": data.get("file_type", "未知"),
        "count": data.get("count", 0),
        "name": name,
        "size": data.get("size", 0),
        "screenshots": [s.get("screenshot") for s in (data.get("screenshots") or []) if s.get("screenshot")],
        "hint": "可预览单视频（小概率失效）",
    }


def main():
    p = argparse.ArgumentParser(description="磁力狗搜索 / whatslink 预览")
    sub = p.add_subparsers(dest="command")

    sp = sub.add_parser("search", help="搜索磁力")
    sp.add_argument("keyword")
    sp.add_argument("--sort", default="relevance", choices=list(SORT_MAPPING.keys()))
    sp.add_argument("--max-results", type=int, default=5)
    sp.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT)
    sp.add_argument("--base-url", default="")

    pp = sub.add_parser("preview", help="预览磁力")
    pp.add_argument("magnet")
    pp.add_argument("--proxy", default="")
    pp.add_argument("--timeout", type=int, default=30)

    args = p.parse_args()
    cfg = load_config()

    if args.command == "search":
        base_url = resolve(args.base_url, ["MAGNET_BASE_URL"], "magnet_url", cfg)
        result = asyncio.run(search_magnets(args.keyword, SORT_MAPPING[args.sort],
                                            base_url, args.max_results, args.timeout))
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif args.command == "preview":
        if not args.magnet.startswith("magnet:"):
            print(json.dumps({"success": False, "error": "请输入合法的磁力链接"}, ensure_ascii=False))
            return
        proxy = resolve(args.proxy, ["HTTPS_PROXY", "ALL_PROXY"], "proxy", cfg)
        # 流程：先直连 → 失败再用 cfg 中的 proxy 二次尝试
        first = asyncio.run(preview_whatslink(args.magnet, timeout=args.timeout, proxy=""))
        if first.get("success"):
            print(json.dumps(first, ensure_ascii=False, indent=2))
            return
        if proxy:
            second = asyncio.run(preview_whatslink(args.magnet, timeout=args.timeout, proxy=proxy))
            print(json.dumps(second, ensure_ascii=False, indent=2))
            return
        print(json.dumps({**first, "hint": "直连失败：请在 config.json 设置 proxy 字段（如 socks5://127.0.0.1:7890）后重试"}, ensure_ascii=False, indent=2))
    else:
        p.print_help()


if __name__ == "__main__":
    main()
