# -*- coding: utf-8 -*-
"""聚合搜索主入口：并行调用 PanSou 与磁力狗，统一渲染。"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import threading
from pathlib import Path

from common import load_config, resolve

import pansou

HERE = Path(__file__).resolve().parent
MAGNET_PY = HERE / "magnet.py"

CLOUD_LABEL = {
    "baidu": "百度网盘", "aliyun": "阿里云盘", "quark": "夸克网盘",
    "guangya": "光鸭云盘", "tianyi": "天翼云盘", "uc": "UC网盘",
    "mobile": "移动云盘", "115": "115网盘", "pikpak": "PikPak",
    "xunlei": "迅雷网盘", "123": "123网盘",
    "magnet": "磁力链接", "ed2k": "电驴", "others": "其他",
}


def run_pansou(args, cfg, store):
    base_url = resolve(args.pansou_url, "PANSOU_BASE_URL", "pansou_url", cfg)
    token = resolve(args.pansou_token, "PANSOU_TOKEN", "pansou_token", cfg)
    if not base_url:
        store["pansou"] = {"ok": False, "error": "未配置 pansou_url，请运行 doctor.py"}
        return
    try:
        cloud_types = [s.strip() for s in args.cloud_types.split(",") if s.strip()] if args.cloud_types else None
        include = [s.strip() for s in args.include.split(",") if s.strip()] if args.include else None
        exclude = [s.strip() for s in args.exclude.split(",") if s.strip()] if args.exclude else None
        data = pansou.search(base_url, args.kw, cloud_types=cloud_types,
                             include=include, exclude=exclude,
                             refresh=args.refresh, token=token, timeout=args.timeout)
        merged = (data.get("data") or data).get("merged_by_type") or {}
        store["pansou"] = {"ok": True, "merged": merged}
    except Exception as e:
        store["pansou"] = {"ok": False, "error": f"PanSou 调用失败: {e}"}


def run_magnet(args, cfg, store):
    base_url = resolve(args.magnet_url, "MAGNET_BASE_URL", "magnet_url", cfg)
    cmd = [sys.executable, str(MAGNET_PY), "search", args.kw,
           "--sort", args.magnet_sort, "--max-results", str(args.magnet_max),
           "--timeout", str(args.timeout)]
    if base_url:
        cmd += ["--base-url", base_url]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=args.timeout + 30)
        if proc.returncode != 0:
            store["magnet"] = {"ok": False, "error": (proc.stderr or "调用失败").strip()}
            return
        data = json.loads(proc.stdout)
        if not data.get("success", True):
            store["magnet"] = {"ok": False, "error": data.get("error", "magnet 失败")}
            return
        store["magnet"] = {"ok": True, "results": data.get("results") or []}
    except Exception as e:
        store["magnet"] = {"ok": False, "error": f"magnet 调用失败: {e}"}


def extract_infohash(magnet_url: str) -> str:
    m = re.search(r"btih:([a-fA-F0-9]{40})", magnet_url or "")
    return m.group(1).lower() if m else (magnet_url or "")


def render(args, store):
    out = [f"🔎 关键词: {args.kw}"]
    unified = []

    pan = store.get("pansou")
    if args.source in ("all", "pan"):
        out.append("\n【网盘 · PanSou】")
        if not pan:
            out.append("  (未执行)")
        elif not pan.get("ok"):
            out.append(f"  ⚠️ 失败: {pan.get('error')}")
        else:
            shown_groups, shown_items = 0, 0
            for ctype, items in pan["merged"].items():
                if not items:
                    continue
                if ctype == "magnet":
                    for it in items:
                        unified.append({
                            "title": (it.get("note") or "").strip().replace("\n", " "),
                            "size": "", "create_time": "",
                            "magnet_link": it.get("url") or "",
                            "source": it.get("source") or "PanSou",
                        })
                    continue
                shown_groups += 1
                label = CLOUD_LABEL.get(ctype, ctype)
                out.append(f"\n## {label}（{len(items)} 条）")
                for it in items[: args.limit_per_type]:
                    note = (it.get("note") or "").strip().replace("\n", " ")
                    line = f"- {note}" if note else "-"
                    line += f"\n  {it.get('url') or ''}"
                    if it.get("password"):
                        line += f"  | 提取码: {it['password']}"
                    if it.get("source"):
                        line += f"  | {it['source']}"
                    out.append(line)
                    shown_items += 1
                if len(items) > args.limit_per_type:
                    out.append(f"  …还有 {len(items) - args.limit_per_type} 条未显示")
            if shown_groups == 0:
                out.append("  未命中任何网盘资源。")
            else:
                out.insert(1, f"  共 {shown_groups} 类网盘，展示 {shown_items} 条")

    mag = store.get("magnet")
    if args.source in ("all", "magnet"):
        if mag and mag.get("ok"):
            for r in mag.get("results") or []:
                unified.append({
                    "title": (r.get("title") or "").strip().replace("\n", " "),
                    "size": r.get("size") or "",
                    "create_time": r.get("create_time") or "",
                    "magnet_link": r.get("magnet_link") or "",
                    "source": "磁力狗",
                })

        out.append("\n【磁力 · 统一列表】")
        if mag and not mag.get("ok"):
            out.append(f"  ⚠️ 磁力狗失败: {mag.get('error')}")
        if not unified:
            out.append("  未命中磁力资源。")
        else:
            seen = set()
            deduped = []
            for r in unified:
                key = extract_infohash(r["magnet_link"])
                if not key or key in seen:
                    continue
                seen.add(key)
                deduped.append(r)
            for i, r in enumerate(deduped[: args.magnet_display_max], 1):
                title = r.get("title") or "未命名磁力"
                meta = " | ".join([x for x in [r.get("size"), r.get("create_time"), r.get("source")] if x])
                if meta:
                    out.append(f"{i}) {title}  | {meta}\n   {r['magnet_link']}")
                else:
                    out.append(f"{i}) {title}\n   {r['magnet_link']}")
            if len(deduped) > args.magnet_display_max:
                out.append(f"  …还有 {len(deduped) - args.magnet_display_max} 条磁力未显示")
            out.append("\n提示：所有磁力链接都可以预览视频/文件结构（小概率失效），回复「预览磁力第N个」即可。")
    return "\n".join(out)


def main():
    p = argparse.ArgumentParser(description="跨平台聚合搜索：网盘 + 磁力")
    p.add_argument("--kw", required=True)
    p.add_argument("--source", choices=["all", "pan", "magnet"], default="all")

    p.add_argument("--cloud-types", default="")
    p.add_argument("--include", default="")
    p.add_argument("--exclude", default="")
    p.add_argument("--refresh", action="store_true")
    p.add_argument("--limit-per-type", type=int, default=5)
    p.add_argument("--pansou-url", default="")
    p.add_argument("--pansou-token", default="")

    p.add_argument("--magnet-sort", choices=["relevance", "hot", "time", "length"], default="relevance")
    p.add_argument("--magnet-max", type=int, default=5)
    p.add_argument("--magnet-display-max", type=int, default=12)
    p.add_argument("--magnet-url", default="")

    p.add_argument("--timeout", type=int, default=60)
    p.add_argument("--raw", action="store_true")
    args = p.parse_args()

    cfg = load_config()
    store = {}
    threads = []
    if args.source in ("all", "pan"):
        threads.append(threading.Thread(target=run_pansou, args=(args, cfg, store)))
    if args.source in ("all", "magnet"):
        threads.append(threading.Thread(target=run_magnet, args=(args, cfg, store)))
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    if args.raw:
        print(json.dumps(store, ensure_ascii=False, indent=2))
        return
    print(render(args, store))


if __name__ == "__main__":
    main()
