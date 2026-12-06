"""Render text, pencil reveals and photo page turns into H.264 MP4."""
from bisect import bisect_right
from pathlib import Path
import math
import os
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

W, H, FPS = 1920, 1080, 30
FW, FH, X, Y = 1760, 880, 80, 86
BACKGROUND = "#f4ece2"
INK = "#42271b"


def clamp(value):
    return max(0, min(1, value))


def smooth(value):
    return value * value * (3 - 2 * value)


def picture(path):
    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source).convert("RGB")
        return ImageOps.pad(image, (FW, FH), method=Image.Resampling.LANCZOS, color=BACKGROUND)


def centered(fonts,draw,text,y,size,outlined=False):
    if text:
        draw.multiline_text((W//2,y),text,font=fonts[size],anchor='ma',align='center',spacing=5,fill=INK,
                            stroke_width=2 if outlined else 0,stroke_fill='#fff4e4')
def reveal_image(ink,photo,eased):
    edge=(-22+144*eased)*FW/100
    mask=np.clip((edge+FW*.15-np.arange(FW))/(FW*.30),0,1)
    strip=Image.fromarray((mask*255).astype('uint8').reshape(1,FW))
    return Image.composite(photo,ink,strip.resize((FW,FH)))
def overlay_turn(canvas,photo,eased):
    theta=math.radians(94*eased)
    if theta>=math.pi/2:
        return
    # Project the free edge toward the spine as the photo turns away.
    denominator=1+FW*math.sin(theta)/1320
    right=FW*math.cos(theta)/denominator
    inset=FH/2*(1-1/denominator)
    if right<1:
        return
    corners=[(0,0),(0,FH),(right,FH-inset),(right,inset)]
    source_corners=[(0,0),(0,FH),(FW,FH),(FW,0)]
    rows=[];values=[]
    for (x,y),(u,v) in zip(corners,source_corners):
        rows.extend([(x,y,1,0,0,0,-u*x,-u*y),(0,0,0,x,y,1,-v*x,-v*y)])
        values.extend((u,v))
    coeff=np.linalg.solve(rows,values)
    card=photo.transform((max(1,math.ceil(right)),FH),Image.Transform.PERSPECTIVE,coeff,Image.Resampling.BILINEAR)
    mask=Image.new('L',card.size)
    ImageDraw.Draw(mask).polygon(corners,fill=255)
    canvas.paste(card,(X,Y),mask)
def typed(text,elapsed,length):
    return text[:math.floor(len(text)*clamp(elapsed/length))]
def encoder(path, music, duration):
    command = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
        "-r", str(FPS), "-i", "pipe:0",
    ]
    if music:
        command += ["-i", str(music), "-map", "0:v:0", "-map", "1:a:0",
                    "-c:a", "aac", "-b:a", "192k"]
    else:
        command += ["-map", "0:v:0", "-an"]
    command += [
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        "-t", str(duration), "-y", str(path),
    ]
    return subprocess.Popen(command, stdin=subprocess.PIPE)


def render_frames(project, encoders):
    font = os.environ.get("PENCIL_ALBUM_FONT", "/System/Library/Fonts/Supplemental/Songti.ttc")
    fonts = {size:ImageFont.truetype(font,size) for size in (27,34,40,46,56)}
    pictures = [picture(path) for path in project["photos"]]
    drawings = [picture(path) for path in project["sketch_paths"]]
    duration = project["duration"]
    frames = max(1, math.ceil(duration * FPS))
    starts, wishes, lines = (project[key] for key in ("starts", "wishes", "lines"))
    closing, love = project["closingNote"], project["closingLove"]
    cues = project["cues"]
    last_key = last_frames = None

    def lyric_at(t):
        return next((text for start,end,text in reversed(cues) if start<=t<end), "")

    for frame in range(frames):
        t=frame/FPS
        i=bisect_right(starts,t)-1
        elapsed=t-starts[i]
        end=i==project["endingIndex"]
        length=(starts[i+1] if i+1<len(starts) else duration)-starts[i]
        hold=min(5.4,length*.46)
        reveal_length=min(4.8,length*.39)
        reveal=1 if end else clamp((elapsed-hold)/reveal_length)
        zoom_phase=0 if end else clamp((elapsed-hold-reveal_length)/max(1,length-hold-reveal_length))
        zoom=1+.08*math.sin(math.pi*zoom_phase)**2
        turning=i>0 and elapsed<min(.95,length*.2)
        delay=.18 if i==0 else min(.95,hold*.2)
        typing=min(3,hold*.60)
        wish='' if end or reveal==1 else typed(wishes[i],elapsed-delay,typing)
        signature='' if end or reveal==1 else typed(project["signature"],elapsed-delay-typing,min(.65,hold*.15))
        note=typed(closing,elapsed-length*.05,length*.42) if end else ''
        signoff=typed(love,elapsed-length*.56,length*.15) if end else ''
        lyric=lyric_at(t)
        key=(i,round(reveal,5),round(zoom,5),frame if turning else None,wish,signature,note,signoff,lyric)
        if key!=last_key:
            canvas=Image.new('RGB',(W,H),BACKGROUND)
            photo=pictures[i]
            if reveal==0:
                stage=drawings[i]
            elif reveal<1:
                stage=reveal_image(drawings[i],photo,smooth(reveal))
            elif zoom>1.0001:
                cw,ch=FW/zoom,FH/zoom
                stage=photo.resize((FW,FH),Image.Resampling.BILINEAR,box=((FW-cw)/2,(FH-ch)/2,(FW+cw)/2,(FH+ch)/2))
            else:
                stage=photo
            canvas.paste(stage,(X,Y))
            if turning:
                overlay_turn(canvas,pictures[i-1],smooth(elapsed/min(.95,length*.2)))
            draw=ImageDraw.Draw(canvas)
            if not end:
                centered(fonts,draw,lines[i],16,46)
                if wish:
                    if reveal>0:
                        layer=Image.new('RGB',(W,120))
                        layer.paste(canvas.crop((0,825,W,945)))
                        centered(fonts,ImageDraw.Draw(layer),wish,9,40,True)
                        centered(fonts,ImageDraw.Draw(layer),signature,59,27,True)
                        canvas.paste(layer,(0,825),Image.new('L',layer.size,int(255*(1-smooth(reveal)))))
                    else:
                        centered(fonts,draw,wish,834,40,True)
                        centered(fonts,draw,signature,884,27,True)
            else:
                centered(fonts,draw,note,110,34,True)
                centered(fonts,draw,signoff,874,56,True)
            silent=canvas.tobytes()
            if lyric:
                centered(fonts,ImageDraw.Draw(canvas),lyric,985,40)
                with_lyrics=canvas.tobytes()
            else:
                with_lyrics=silent
            last_frames=(silent,with_lyrics)
            last_key=key
        for variant,proc in encoders.items():
            proc.stdin.write(last_frames[variant == "full"])
        if frame%900==0:
            print(f'{t:.0f}s / {duration:.0f}s',flush=True)


def export(project, directory: Path, variant):
    directory.mkdir(parents=True, exist_ok=True)
    variants = ("full", "silent") if variant == "both" else (variant,)
    with TemporaryDirectory(prefix=".pencil-export-", dir=directory) as tmp:
        outputs = {mode:Path(tmp) / (mode + ".mp4") for mode in variants}
        encoders = {}
        try:
            for mode,path in outputs.items():
                music = project["music"] if mode == "full" else None
                encoders[mode] = encoder(path, music, project["duration"])
            render_frames(project, encoders)
        finally:
            for process in encoders.values():
                try:
                    process.stdin.close()
                except BrokenPipeError:
                    pass
            statuses = [process.wait() for process in encoders.values()]
        if any(statuses):
            raise ValueError(f"FFmpeg 导出失败，退出码 {statuses}")
        for mode,path in outputs.items():
            name = "相册-无音乐无歌词.mp4" if mode == "silent" else "相册-完整版.mp4"
            output = directory / name
            index = 2
            while output.exists():
                output = directory / f"{Path(name).stem}-{index}.mp4"
                index += 1
            path.rename(output)
            print(output.resolve())
