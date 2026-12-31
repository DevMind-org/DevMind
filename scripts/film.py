"""Edit actual Playwright recordings and add synchronized narration and text panels."""

import html
import json
from pathlib import Path
import subprocess
import wave

from imageio_ffmpeg import get_ffmpeg_exe
from playwright.sync_api import sync_playwright

folder = Path(".devmind/output/playwright").resolve()
output = Path("docs/demo")
output.mkdir(exist_ok=True, parents=True)
path = folder / "narration.json"
scenes = json.loads(Path("docs/demo/scenes.json").read_text(encoding="utf8"))
path.write_text(json.dumps(scenes), encoding="utf8")
subprocess.run(
    ["powershell.exe", "-NoProfile", "-File", "scripts/narrate.ps1", "-Plan", str(path)], check=True
)
ffmpeg = get_ffmpeg_exe()


def stamp(t):
    return f"{int(t) // 60:02}:{int(t) % 60:02}"


def encode(*args):
    subprocess.run([ffmpeg, "-loglevel", "error", "-y", *args], check=True)


script = [
    "# DevMind · narrated walkthrough",
    "",
    "Real browser captures. Loading and inference waits are cut. Frames are held for narration. Speech is synthesized locally with Windows Zira.",
    "",
]
total = 0
with sync_playwright() as pw:
    browser = pw.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1920, "height": 1080})
    for n, item in enumerate(scenes, 1):
        key = item["key"]
        src = item["source"]
        wav = folder / (key + ".wav")
        with wave.open(str(wav)) as sound:
            duration = round(sound.getnframes() / sound.getframerate() + 1.15, 2)

        def safe(k):
            return html.escape(item[k])

        title = safe("title")
        page.set_content(f"""<style>
        *{{box-sizing:border-box}}body{{margin:0;background:#0c2038;color:#f0f8ff;font:26px 'Segoe UI',sans-serif}}
        header,footer{{position:absolute;left:48px;display:flex;align-items:center;width:1340px;height:90px;justify-content:space-between}}
        header{{top:0;font-weight:600}}footer{{bottom:0;color:#c0d3e7;font-size:24px}}
        .brand{{font-size:32px;letter-spacing:-1px}}b{{color:#5ee1cf}}aside{{position:absolute;right:0;width:480px;padding:65px 42px;background:#102e4b;height:100%}}
        .label{{font-size:22px;letter-spacing:3px;font-weight:650;color:#68decf}}h1{{font-size:53px;line-height:1.08;letter-spacing:-1.9px;margin:68px 0 32px}}
        p{{line-height:1.46;color:#d3e2f1;font-size:29px}}.detail{{position:absolute;bottom:105px;left:42px;right:42px;padding-top:25px;border-top:1px solid #54718e;font-size:24px;line-height:1.45;color:#9ddfef}}
        .track{{position:absolute;bottom:48px;height:6px;background:#3b5871;left:42px;width:396px}}.fill{{background:#55dfcf;height:6px;width:{100 * n / len(scenes)}%}}
        </style><header><span class=brand>Dev<b>Mind</b></span><span>Software engineering with local language models</span></header>
        <aside><div class=label>{n:02} / {len(scenes):02} &nbsp; · &nbsp; {safe("chapter")}</div><h1>{title}</h1><p>{safe("note")}</p><div class=detail>{safe("detail")}</div><div class=track><div class=fill></div></div></aside>
        <footer><span>Recorded application &nbsp; · &nbsp; Waits shortened, frames held</span><span>Built with Qwen</span></footer>""")
        assert (
            page.locator("p").bounding_box()["y"] + page.locator("p").bounding_box()["height"]
            < page.locator(".detail").bounding_box()["y"] - 15
        )
        image = folder / (key + "-panel.png")
        page.screenshot(path=image)
        start = item["start"]
        length = item["clip"]
        clip = folder / f"{n:02}.mp4"
        encode(
            "-loop",
            "1",
            "-framerate",
            "24",
            "-i",
            str(image),
            "-ss",
            str(start),
            "-t",
            str(length),
            "-i",
            str(folder / (src + ".webm")),
            "-i",
            str(wav),
            "-filter_complex",
            "[1:v]fps=24,scale=1440:900,setpts=PTS-STARTPTS[app];[0:v][app]overlay=0:90:repeatlast=1[v];[2:a]adelay=400:all=1,apad[a]",
            "-map",
            "[v]",
            "-map",
            "[a]",
            "-t",
            str(duration),
            "-c:v",
            "libx264",
            "-threads",
            "3",
            "-preset",
            "veryfast",
            "-crf",
            "19",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-ar",
            "44100",
            "-b:a",
            "112k",
            str(clip),
        )
        script.extend([f"## {stamp(total)} · {item['title']}", "", item["voice"], ""])
        total += duration
        print(n, key, total, flush=True)
    browser.close()
assert total <= 298
(folder / "clips.txt").write_text(
    "".join(f"file '{i:02}.mp4'\n" for i in range(1, len(scenes) + 1))
)
encode(
    "-f",
    "concat",
    "-safe",
    "1",
    "-i",
    str(folder / "clips.txt"),
    "-c",
    "copy",
    "-movflags",
    "+faststart",
    str(output / "DevMind.mp4"),
)
(output / "script.md").write_text("\n".join(script), encoding="utf8")
