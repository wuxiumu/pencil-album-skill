# 彩铅相册 · Pencil Album

在 Mac 上把照片做成可播放的 HTML 相册。彩铅画慢慢显出原照，祝福逐字出现。看过效果后，再导出 1080p MP4。

## 1. 安装依赖

用 Homebrew 安装 Python 和 FFmpeg，再创建虚拟环境。

```sh
brew install python ffmpeg
python3 -m venv .venv
.venv/bin/python -m pip install -r pencil-album/requirements.txt
```

彩铅稿由 Codex 可用的图像编辑工具生成，也可以使用自己准备的同构图画稿。

## 2. 给 Codex 图片地址

将 `pencil-album` 文件夹放入 `~/.codex/skills/` 后，可以这样说：

> 用 $pencil-album，把「/Users/我的用户名/Pictures/相册」做成彩铅显影相册。每页逐字写一句祝福。先给我 HTML 看效果。

背景音乐与 LRC 歌词相互独立，按需提供文件。全程用输入目录里的原图，彩铅稿另存。

## 3. 生成 HTML

也可以自己运行。先新建 `album.json`，填入图片目录：

```json
{
  "image_dir": "/Users/我的用户名/Pictures/相册"
}
```

```sh
.venv/bin/python pencil-album/scripts/album.py preview album.json --out 相册预览.html
```

逐页指定画稿、祝福和片尾时，参照 [示例配置](example.json)。照片和声音都嵌入 HTML，可以离线预览。配了音乐就用整首音乐的时长，其余按每页设定的秒数播放。

## 4. 导出 MP4

```sh
.venv/bin/python pencil-album/scripts/album.py export album.json --variant both --out exports
```

`full` 使用项目提供的音乐和歌词，`silent` 同时关闭两项，`both` 导出两份。两份都保留照片、祝福、署名及片尾。导出参数为 1920×1080、30 fps、H.264。
