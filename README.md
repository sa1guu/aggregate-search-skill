# Aggregate Search · Portable

跨平台资源聚合搜索 Skill。把 fish2018/pansou 网盘搜索与磁力狗 BT 搜索合二为一，单 Skill 即可外传部署。

## 快速开始

```bash
# 1. 解压后进入目录
cd aggregate-search

# 2. 一键体检（自动装依赖、探测 PanSou / 磁力站 / 是否需要代理）
python scripts/doctor.py

# 3. 开搜
python scripts/aggregate.py --kw "庆余年"

# 4. 预览磁力（先直连，国内自动提示代理）
python scripts/magnet.py preview "magnet:?xt=urn:btih:xxxx"
```

## 依赖

- Python ≥ 3.8（macOS / Linux / Windows 通吃）
- doctor 会自动安装 `httpx[socks] beautifulsoup4 lxml Pillow`
- 网盘搜索需要一个可达的 PanSou 服务（Docker 起：`docker run -d -p 8888:8888 ghcr.io/fish2018/pansou:latest`）

## 配置

- 所有外部地址 / 代理都通过 `命令行 > 环境变量 > config.json > 默认` 读取，**不写死**任何路径或代理。
- 第一次运行 `doctor.py` 会生成 `config.json`，可手工修改。

## 协议

MIT。仅供学习研究。
