---
name: aggregate-search
description: 跨平台资源聚合搜索 Skill。一键搜索网盘资源（基于 fish2018/pansou 后端，覆盖夸克/阿里/百度/115/迅雷/UC/天翼/移动/123/PikPak 等）与磁力 BT 种子（磁力狗），统一输出。支持 Windows / macOS / Linux，自动探测 PanSou 服务地址、自动判断是否需要代理。当用户说「找资源」「搜电影」「搜剧」「搜动漫」「搜番剧」「搜软件」「搜学习资料」「找片」「全网搜」「聚合搜索」「资源搜索」「网盘搜」「磁力搜」「bt 搜」时优先触发本 Skill。
---

# Aggregate Search · Portable

跨平台、零外部 Skill 依赖的聚合资源搜索。把「网盘 + 磁力」一次搜完，并支持磁力预览（whatslink）。

> 设计原则
> 1. 跨平台：所有路径用 `pathlib`；不写死任何绝对路径；不假设用户在 Windows / Linux。
> 2. 自检：首次运行先做一键 doctor（依赖 / Python 版本 / PanSou 可达性 / 代理）。
> 3. 渐进降级：先直连 → 失败再提示开代理；从不主动开/关用户的代理。
> 4. 配置可注入：所有外部地址（PanSou、磁力站、代理）都来自参数 / 环境变量 / 配置文件，按这个顺序优先级生效。

---

## 文件结构

```
aggregate-search/
├── SKILL.md
├── scripts/
│   ├── doctor.py        # 一键体检 + 自动写出 config.json
│   ├── aggregate.py     # 主入口（搜索）
│   ├── pansou.py        # 调 PanSou /api/search 与 /api/health
│   ├── magnet.py        # 磁力狗搜索 + whatslink 预览
│   └── common.py        # 配置加载、HTTP 客户端、跨平台工具
└── config.example.json  # 配置模板（首次运行 doctor 会复制为 config.json）
```

---

## 调用顺序（强烈建议）

第一次使用本 Skill 时，**必须**先执行 doctor 自检：

```bash
python scripts/doctor.py
```

doctor 会：
1. 检查 Python ≥ 3.8。
2. 检查 / 安装 `httpx[socks]`、`beautifulsoup4`、`lxml`、`Pillow`（用 `python -m pip install --user` 安装；失败则提示用户用国内镜像）。
3. 探测 PanSou 服务：
   - 优先级：`--pansou-url` 参数 → 环境变量 `PANSOU_BASE_URL` → 配置文件 → 候选列表（`http://localhost:8888`、`http://127.0.0.1:8888`、`http://host.docker.internal:8888`）
   - 命中 `/api/health` 的第一个就锁定。
4. 探测磁力站：默认 `https://clg.clgapp4.xyz`，HEAD 失败则提示用户去 `https://ciligoufabuye3.xyz` 取最新域名，用 `--magnet-url` 覆写。
5. **不主动开代理**。直连 `whatslink.info/api/v1/link` 探测：
   - 直连成功 → `proxy_required=false`
   - 直连失败 → `proxy_required=true`，提示用户在配置中填入代理（如 `socks5://127.0.0.1:7890`）。**绝对不要替用户启动 Clash / V2Ray**。
6. 把以上所有结果写入与 SKILL 同级的 `config.json`。后续 `aggregate.py` / `magnet.py` 自动读取。

---

## 配置加载顺序（适用于所有脚本）

```
命令行参数  >  环境变量  >  config.json  >  内置默认
```

| 配置项 | 命令行 | 环境变量 | config.json key | 默认 |
|--------|--------|----------|-----------------|------|
| PanSou 地址 | `--pansou-url` | `PANSOU_BASE_URL` | `pansou_url` | `http://localhost:8888` |
| PanSou Token | `--pansou-token` | `PANSOU_TOKEN` | `pansou_token` | 空 |
| 磁力站地址 | `--magnet-url` | `MAGNET_BASE_URL` | `magnet_url` | `https://clg.clgapp4.xyz` |
| 代理 | `--proxy` | `HTTPS_PROXY` / `ALL_PROXY` | `proxy` | 空（直连） |

---

## 主用法

### 1. 聚合搜索（默认推荐）

```bash
python scripts/aggregate.py --kw "庆余年"
```

可选参数（不写就用 doctor 探测/默认）：

```bash
python scripts/aggregate.py --kw "庆余年" \
  --cloud-types quark,baidu \
  --magnet-max 5 \
  --magnet-display-max 12 \
  --limit-per-type 5
```

### 2. 仅网盘 / 仅磁力

```bash
python scripts/aggregate.py --kw "凡人修仙传" --source pan
python scripts/aggregate.py --kw "凡人修仙传" --source magnet
```

### 3. 预览磁力（whatslink，仅此一种）

```bash
python scripts/magnet.py preview "magnet:?xt=urn:btih:xxxx"
```

- 第一次走直连，失败再读取 `config.json` 的 `proxy` 字段；都失败则返回 `success=false` 并附带 `hint=请在 config.json 设置 proxy 后重试`。
- **不再尝试 DHT 等任何回退**。

---

## 给用户的回复展示规约

1. 先一行报命中数：「找到 N 条网盘 + M 条磁力」。
2. 网盘按类型分组，每类最多 `--limit-per-type` 条；磁力**全部合到一个【磁力 · 统一列表】**，编号 + 标题 + 大小 + 时间 + 来源 + 链接。
3. 链接不要用代码块包裹，方便长按复制。
4. 输出磁力后追加一句：「所有磁力链接都可以预览视频/文件结构（小概率失效），回复『预览磁力第N个』即可」。
5. 用户回复编号 → 调用 `magnet.py preview`。

## 失败减项 / 排错速查（实战经验）

| 现象 | 真因 | 修复 |
|------|------|------|
| `'NoneType' object has no attribute 'strip'` | whatslink 返回字段缺失 / 子进程 GBK 解码炸 | 已用 utf-8 解码 + 字段 `or ""` 兜底 |
| `connect to 127.0.0.1:8888 failed` | PanSou 没起 | `docker ps` 看 pansou 容器 |
| 磁力搜返回 0 条 | 磁力狗换域名 | `--magnet-url` 指新址 |
| whatslink 直连超时 | 国内网络 | 让用户在 config 里填代理；不要自动改 |
| Windows 控制台打印中文乱码 | GBK 控制台 | 脚本已强制 stdout=utf-8；调用方设 `PYTHONIOENCODING=utf-8` |

## 卸载

直接删除 Skill 目录即可，本 Skill 不写系统注册表 / 服务 / 全局环境变量。

## 许可

MIT。底层依赖：[fish2018/pansou](https://github.com/fish2018/pansou)、`whatslink.info`、磁力狗站点。仅供学习研究。
