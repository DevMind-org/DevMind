"""Cut local recordings into an audio-free walkthrough, retaining the recording clock."""

import hashlib
import html
import json
from pathlib import Path
import re
import subprocess
import sys

from imageio_ffmpeg import get_ffmpeg_exe
from playwright.sync_api import sync_playwright

root = Path(".devmind/silent")
dest = Path("docs/demo")
ffmpeg = get_ffmpeg_exe()
escape = html.escape


def read(key):
    return json.loads((root / (key + ".json")).read_text(encoding="utf8"))


def encode(*args):
    subprocess.run([ffmpeg, "-loglevel", "error", "-y", *map(str, args)], check=True)


def stamp(sec):
    return f"{sec // 60:02}:{sec % 60:02}"


def short(code):
    return "\n".join(line for line in code.splitlines() if line.strip())


def colored(code):
    def paint(line):
        if line.startswith(("+ ", "- ")):
            return (
                '<span class="'
                + ("yes" if line[0] == "+" else "no")
                + '">'
                + escape(line)
                + "</span>"
            )
        line = escape(line)
        return re.sub(
            r"\b(from|import|def|if|return|else|raise|assert|with|except|try|as|and|or|[0-9]+)\b",
            lambda m: "<b>" + m[0] + "</b>",
            line,
        )

    return "\n".join(paint(line) for line in code.splitlines())


css = """
*{box-sizing:border-box}body{margin:0;font-family:'Segoe UI',sans-serif;color:#12294a;background:#f2f6fb}
.sheet{position:relative;width:1920px;height:960px;padding:54px 82px;background:linear-gradient(117deg,#edf6fb,#f8fbff)}
header,.row,.tag,footer,.bar{display:flex;align-items:center;justify-content:space-between}
header{font-size:27px;font-weight:600;color:#486786}
.logo{font-weight:700;color:#153665;font-size:34px;letter-spacing:-1px}.logo em{font-style:normal;color:#027b97}
.tag{gap:18px}.tag:before{content:'';background:#12bed0;width:14px;height:14px;border-radius:8px}
h1{font-size:62px;line-height:1.14;letter-spacing:-2px;margin:42px 0 34px}
.panel{background:#0b203a;color:#edf7ff;border-radius:22px;overflow:hidden}
.bar{font-size:26px;color:#b3cfeb;padding:19px 34px;background:#163553;font-weight:500}
.bar strong{color:white;font-size:28px}
pre{margin:0;padding:26px 38px 34px;font:30px/1.42 Consolas,monospace;white-space:pre-wrap;overflow-wrap:anywhere}
pre b{color:#57ddf0;font-weight:500}.no{color:#ffa994}.yes{color:#71f4c8}
.row{align-items:stretch;gap:34px}.row>div{flex:1;min-width:0}
.note{padding:35px 43px;background:white;border:1px solid #cbdde9;border-radius:22px;font-size:32px;line-height:1.45}
.note h2{font-size:38px;margin:0 0 23px;letter-spacing:-.6px}
.note p{margin:8px 0 23px}.note code{font:30px Consolas;color:#166287}
.metric{font-size:64px;font-weight:650;color:#11667c;letter-spacing:-2px}
.small{font-size:25px;color:#50718d;margin-top:20px}
.term pre{line-height:1.29;font-size:30px;white-space:pre}.term .bar{font-family:Consolas;font-size:28px}
footer{position:absolute;width:1920px;height:120px;background:#0a2040;padding:0 52px;color:white;bottom:0;border-top:1px solid #19385d}
footer .step{display:flex;align-items:center;gap:19px;font-size:26px;font-weight:650;color:#72e9df;letter-spacing:1px}
footer .num{border:2px solid #36cabc;padding:5px 12px;border-radius:10px;font-size:26px}
footer .line{font-size:33px;font-weight:500;letter-spacing:-.2px;white-space:nowrap}
footer .count{color:#b3d0e6;font:25px Consolas}.track{position:absolute;bottom:0;height:6px;width:100%;background:#244567}
"""


def pane(name, side, code, px=30):
    return f'<div class="panel"><div class="bar"><strong>{escape(name)}</strong>{escape(side)}</div><pre style="font-size:{px}px">{colored(code)}</pre></div>'


def note(head, body):
    return f'<div class="note"><h2>{head}</h2>{body}</div>'


def pair(a, b):
    return '<div class="row">' + a + b + "</div>"


def panels(report, evidence):
    code = Path("examples/postage/rates.py").read_text(encoding="utf8")
    gen = report["tests"]["generated"]
    model = short(gen["test_dm_model.py"])
    contract = gen["test_dm_contract.py"]
    contract = "\n".join(
        x for x in contract.splitlines() if x.startswith("def test_") or "postage(50)" in x
    )
    fix = report["fixes"]["fixes"][0]
    old = next(x for x in code.splitlines() if fix["before"] in x)
    new = old.replace(fix["before"], fix["after"], 1)
    yield (
        "code",
        "Le seuil de livraison gratuite",
        "Code source",
        pane("rates.py", "Livraison Express", code.rstrip(), 35)
        + (
            '<div class="small">Fichiers analysés &nbsp; / &nbsp; '
            + escape(" & ".join(report["paths"]))
            + "</div>"
        ),
    )
    yield (
        "gen",
        "Deux sources de tests",
        "Modules exécutés",
        pair(
            pane("test_dm_model.py", "T2 · extrait", model, 25),
            pane("test_dm_contract.py", "Contrat · extrait", contract, 25),
        ),
    )
    for label, heading in [
        ("combined", "Le test de régression révèle le défaut"),
        ("repaired", "La même suite après correction"),
    ]:
        out = evidence["tests"][label]["stdout"]
        lines = [
            x.rstrip()
            for x in out.splitlines()
            if " PASSED" in x or " FAILED" in x or "assert 5 == 0" in x or " passed in " in x
        ]
        assert len(lines) >= 12
        log = "\n".join(escape(x) for x in lines)
        log = re.sub(
            r"\b(PASSED|FAILED)\b",
            lambda m: '<span class="'
            + ("yes" if m[0] == "PASSED" else "no")
            + '">'
            + m[0]
            + "</span>",
            log,
        )
        name = "Version initiale" if label == "combined" else "Copie corrigée"
        body = (
            '<div class="panel term"><div class="bar"><strong>$ '
            + escape(" ".join(evidence["command"]))
            + "</strong>"
            + name
            + "</div><pre>"
            + log
            + "</pre></div>"
        )
        yield label, heading, "Docker · réexécution · extraits de la sortie pytest", body
    diff = "- " + old + "\n+ " + new
    yield (
        "diff",
        "Corriger la condition en conservant le test",
        "Comparaison sur une copie isolée",
        pane("rates.py", "diff", diff, 39)
        + '<div style="height:36px"></div>'
        + pair(
            note(
                "Cas limite",
                "<code>assert postage(50) == 0</code><p>À 50, le contrat prévoit la gratuité.</p>",
            ),
            note(
                "Intervention humaine",
                "La suggestion du modèle contredit le contrat. Le correctif limité à cet exemple conserve l’assertion d’origine.",
            ),
        ),
    )
    ci = read("ci")
    assert all(j["conclusion"] == "success" for j in ci["jobs"])
    yield (
        "ci",
        "Les contrôles de DevMind sur GitHub",
        "GitHub Actions · résultats du dépôt DevMind",
        pair(
            *(
                note(
                    escape(j["name"]),
                    '<div class="metric">✓ '
                    + escape(j["conclusion"])
                    + '</div><p class="small">GitHub Actions · job '
                    + str(j["id"])
                    + "</p>",
                )
                for j in ci["jobs"]
            )
        )
        + '<div style="height:38px"></div>'
        + pane("pytest · DevMind", "Commit " + ci["revision"][:7], ci["tests"], 37)
        + '<div class="small">'
        + escape(ci["repo_full_name"])
        + " &nbsp; / &nbsp; CI #"
        + str(ci["run_id"])
        + "</div>",
    )
    rid = report["run_id"]
    assert (root / "rapport.md").read_bytes() == (root / "api-export.md").read_bytes()
    export = (root / "rapport.md").read_text(encoding="utf8")
    assert rid in export
    sections = [h for h in export.splitlines() if h.startswith("## ")]
    yield (
        "report",
        "Le rapport Markdown exporté",
        "Export de l’application · extraits",
        pair(
            pane("devmind-" + rid[:8] + "….md", "En-tête", "\n".join(export.splitlines()[:6]), 29),
            pane("Sections du rapport", "Extrait", "\n".join(sections[:12]), 28),
        )
        + '<div class="small">SHA-256 &nbsp; '
        + hashlib.sha256(export.encode()).hexdigest()
        + "</div>",
    )


def make_graphics(scenes):
    data = read("report")
    proof = read("evidence")
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport=dict(width=1920, height=960))
        for key, title, tag, body in panels(data, proof):
            page.set_content(
                f'<style>{css}</style><div class="sheet"><header><div class="logo">Dev<em>Mind</em> &nbsp; / &nbsp; {data["run_id"][:8]}</div><div class="tag">{escape(tag)}</div></header><h1>{escape(title)}</h1><article>{body}</article></div>'
            )
            h = page.locator("article").bounding_box()
            bottom = h["y"] + h["height"]
            assert bottom < 946, (key, bottom)
            assert page.locator("pre").evaluate_all(
                "nodes=>nodes.every(n=>n.scrollWidth<=n.offsetWidth+1)"
            ), key
            page.screenshot(path=root / (key + "-sheet.png"))
        page.set_viewport_size({"width": 1920, "height": 120})
        for n, item in enumerate(scenes, 1):
            page.set_content(
                f'<style>{css}</style><footer><div class="step"><span class="num">{item["chapter"]:02}</span>{escape(item["title"].upper())}</div><span class="line">{escape(item["caption"])}</span><span class="count">{n:02} / {len(scenes):02}</span></footer><div class="track"></div>'
            )
            widths = [page.locator("." + cl).bounding_box() for cl in ("step", "line", "count")]
            assert all(a["x"] + a["width"] + 20 < b["x"] for a, b in zip(widths, widths[1:])), (
                n,
                widths,
            )
            assert widths[0]["height"] < 75 and widths[1]["height"] < 65, (n, widths)
            page.screenshot(path=root / f"label{n:02}.png")
        browser.close()


def render(n, item, elapsed, total):
    sec = item["duration"]
    length = sec
    start = item.get("start", 0)
    name = item["source"]
    if name.endswith(".webm"):
        length = min(sec, item.get("clip", sec))
        args = ["-ss", start, "-t", length, "-i", root / name]
    else:
        args = ["-framerate", 25, "-i", root / name]
    filt = (
        "[0:v]setpts=PTS-STARTPTS,fps=25,scale=1920:960:flags=lanczos,setsar=1,pad=1920:1080:0:0,"
        "tpad=stop_mode=clone:stop_duration=" + str(sec) + "[video];"
        "[video][1:v]overlay=0:960:repeatlast=1[main];"
        "color=c=0x32d4ca:size=1920x6:rate=25[progress];"
        f"[main][progress]overlay=x='-1920+1920*({elapsed}+t)/{total}':y=1074,format=yuv420p[v]"
    )
    target = root / f"scene{n:02}.mp4"
    encode(
        *args,
        "-i",
        root / f"label{n:02}.png",
        "-filter_complex",
        filt,
        "-map",
        "[v]",
        "-an",
        "-frames:v",
        sec * 25,
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        17,
        "-threads",
        5,
        "-pix_fmt",
        "yuv420p",
        target,
    )


def build():
    plan = json.loads((dest / "silent-scenes.json").read_text(encoding="utf8"))
    total = sum(item["duration"] for item in plan)
    assert total <= 300
    make_graphics(plan)
    if "graphics" in sys.argv:
        return
    text = [
        "# DevMind · Texte à lire pour la démonstration",
        "",
        f"Durée de la vidéo silencieuse — {stamp(total)}. Les horaires servent de repères. Lisez uniquement les paragraphes. Laissez une courte pause entre les séquences. Les temps d’attente ont été raccourcis et certaines images sont prolongées.",
        "",
    ]
    elapsed = 0
    paths = []
    for i, item in enumerate(plan, 1):
        stop = elapsed + item["duration"]
        text.extend(
            [f"## {stamp(elapsed)} – {stamp(stop)} · {item['title']}", "", item["voice"], ""]
        )
        paths.append(f"file 'scene{i:02}.mp4'")
        if len(sys.argv) == 1 or str(i) in sys.argv:
            render(i, item, elapsed, total)
        print(i, elapsed, item["title"], flush=True)
        elapsed = stop
    (dest / "lecture-fr.md").write_text("\n".join(text), encoding="utf8")
    (root / "silent.txt").write_text("\n".join(paths) + "\n", encoding="utf8")
    encode(
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        root / "silent.txt",
        "-map",
        "0:v:0",
        "-c:v",
        "copy",
        "-an",
        "-movflags",
        "+faststart",
        dest / "DevMind-silent.mp4",
    )


if __name__ == "__main__":
    build()
