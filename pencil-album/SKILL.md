---
name: pencil-album
description: 在 Mac 上把用户指定的照片目录做成彩铅显影纪念相册。支持逐字祝福、署名、片尾照片、自带音乐和 LRC 歌词。先交付可播放 HTML，画面确认后按需导出有声或无音乐无歌词的 MP4。
---

# 彩铅相册

1. **检查依赖。** 第一次使用时检查 Python 3、FFmpeg、Pillow 和 NumPy。缺少工具时用 `brew install python ffmpeg`。在项目输出目录运行 `python3 -m venv .venv`，再用 `.venv/bin/python -m pip install -r <Skill目录>/requirements.txt` 安装 Python 依赖。用该环境运行 Skill 内的 `scripts/album.py`。
2. **准备素材。** 获取用户的照片目录，按文件名自然排序，遵循用户指定的顺序。需要彩铅效果时，用可用的图像编辑工具逐张生成同构图画稿，保留原照片、裁切比例和人物位置。若用户想先选风格，只做一张代表镜头。已生成的画稿可以复用。
3. **生成 HTML。** 在输出目录准备项目 JSON。简单目录用 `image_dir`，有逐页文字或画稿用 `pages`，每项含 `photo`，可选 `sketch`、`heading`、`wish`。另可设 `title`、`signature`、`music`、`lyrics`（LRC 路径）、`seconds_per_page` 和 `ending`（`photo`、`note`、`signoff`）。相对路径以项目 JSON 所在目录为准。音乐缺省为静音，歌词缺省为空。使用 `python scripts/album.py preview 项目.json --out 相册预览.html`，交付可点击的 HTML 链接。
4. **导出视频。** 用户确认或明确要求直接导出后，用 `python scripts/album.py export 项目.json --variant full --out 输出目录`。选项 `silent` 会同时去掉音乐和歌词，`both` 会导出两份。两种视频都保留逐字祝福、署名和片尾。用 ffprobe 核对时长、画幅和音轨数量，抽查开头、显影和片尾。
