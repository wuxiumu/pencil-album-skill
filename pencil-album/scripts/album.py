"""Build a self-contained HTML preview or export a configured album on macOS."""
import argparse
import base64
import html
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import wave

from PIL import Image, ImageOps

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALBUM_ROOT = Path(__file__).resolve().parents[1]


def seconds(path):
    return float(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "csv=p=0", str(path)
    ]))


def read_lrc(path, duration):
    content = path.read_text(encoding="utf-8-sig")
    offset_match = re.search(r"\[offset:([+-]?\d+)\]", content, re.I)
    offset = int(offset_match[1]) / 1000 if offset_match else 0
    stamp = re.compile(r"\[(\d+):(\d+(?:\.\d+)?)\]")
    timed = sorted(
        (max(0, int(m[1]) * 60 + float(m[2]) + offset), stamp.sub("", line).strip())
        for line in content.splitlines() for m in stamp.finditer(line)
    )
    if not timed:
        raise ValueError("LRC 文件需要至少一行 [00:01.20] 格式的时间戳。")
    return [
        [start, min(duration, timed[i+1][0]) if i+1 < len(timed) else duration, words]
        for i, (start, words) in enumerate(timed) if start < duration and words
    ]


def load_project(config_path):
    config = json.loads(config_path.read_text(encoding="utf-8"))
    root = config_path.resolve().parent

    def path(value):
        return (root / Path(value).expanduser()).resolve()

    def optional(key):
        return path(config[key]) if config.get(key) else None

    if config.get("pages"):
        pages = config["pages"]
    else:
        folder = path(config["image_dir"])
        def order(file):
            return [int(part) if part.isdigit() else part.casefold()
                    for part in re.split(r"(\d+)", file.name)]
        pages = [
            {"photo": str(file)} for file in sorted(folder.iterdir(), key=order)
            if file.is_file() and file.suffix.lower() in IMAGE_EXTENSIONS
            and not file.name.startswith(".")
        ]
    if not pages:
        raise ValueError("没有找到 JPG、PNG 或 WebP 图片。")
    photos = [path(page["photo"]) for page in pages]
    sketches = [path(page["sketch"]) if page.get("sketch") else photo
                for page, photo in zip(pages, photos)]
    ending = config.get("ending") or {}
    ending_photo = path(ending["photo"]) if ending.get("photo") else None
    ending_index = len(photos) if ending_photo else -1
    if ending_photo:
        photos.append(ending_photo)
    music = optional("music")
    duration = seconds(music) if music else float(config.get("seconds_per_page", 9)) * len(photos)
    if duration <= 0:
        raise ValueError("视频时长必须大于 0。")
    lrc = optional("lyrics")
    return {
        "photos": photos, "sketch_paths": sketches, "music": music,
        "cues": read_lrc(lrc, duration) if lrc else [],
        "starts": [duration * i / len(photos) for i in range(len(photos))],
        "duration": duration, "endingIndex": ending_index,
        "title": config.get("title", "彩铅相册"),
        "signature": config.get("signature", ""),
        "lines": [page.get("heading", "") for page in pages],
        "wishes": [page.get("wish", "") for page in pages],
        "closingNote": ending.get("note", ""),
        "closingLove": ending.get("signoff", ""),
    }


def data_uri(data, mime):
    return "data:" + mime + ";base64," + base64.b64encode(data).decode("ascii")


def image_uri(path):
    with Image.open(path) as image:
        picture = ImageOps.exif_transpose(image).convert("RGB")
        picture.thumbnail((1600, 900), Image.Resampling.LANCZOS)
        buffer = io.BytesIO()
        picture.save(buffer, "JPEG", quality=88, optimize=True)
    return data_uri(buffer.getvalue(), "image/jpeg")


def preview_audio(music, duration):
    if music:
        # Normalize the browser input format without changing the export source.
        media = subprocess.check_output([
            "ffmpeg", "-v", "error", "-i", str(music), "-map", "0:a:0",
            "-c:a", "libmp3lame", "-b:a", "160k", "-f", "mp3", "pipe:1"
        ])
        return data_uri(media, "audio/mpeg")
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as track:
        track.setparams((1, 1, 8000, 0, "NONE", "not compressed"))
        track.writeframes(bytes([128]) * round(duration * 8000))
    return data_uri(buffer.getvalue(), "audio/wav")


def preview(project, out):
    browser = {key: value for key, value in project.items()
               if key not in {"photos", "sketch_paths", "music"}}
    cached = {}
    for path in {*project["photos"], *project["sketch_paths"]}:
        cached[path] = image_uri(path)
    browser["sources"] = [cached[path] for path in project["photos"]]
    browser["sketches"] = [cached[path] for path in project["sketch_paths"]]
    template = (ALBUM_ROOT / "assets/preview.html").read_text(encoding="utf-8")
    replacements = {
        "__PROJECT__": json.dumps(browser, ensure_ascii=False).replace("<", r"\u003c"),
        "__AUDIO__": preview_audio(project["music"], project["duration"]),
        "__TITLE__": html.escape(project["title"]),
        "__AUDIO_NAME__": html.escape(project["music"].stem) if project["music"] else "静音预览",
        "__DURATION__": str(project["duration"]),
        "__CAPTION_STATUS__": "已加载 LRC 歌词" if project["cues"] else "",
    }
    output = re.sub("|".join(replacements), lambda match: replacements[match[0]], template)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(output, encoding="utf-8")
    print(out.resolve())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("preview", "export"))
    parser.add_argument("project", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--variant", choices=("full", "silent", "both"), default="full")
    args = parser.parse_args()
    if not all(shutil.which(tool) for tool in ("ffmpeg", "ffprobe")):
        parser.error("请先安装 FFmpeg，例如 brew install ffmpeg")
    try:
        project = load_project(args.project)
        if args.action == "preview":
            preview(project, args.out or args.project.parent / "相册预览.html")
        else:
            from render import export
            export(project, args.out or args.project.parent / "exports", args.variant)
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"执行失败：{exc}\n")


if __name__ == "__main__":
    main()
