"""Writes index.html (en) and pt.html from one template: python docs/make_site.py

Release films are picked up from docs/media/grin-<tag>-<lang>.mp4 (poster: same
name with .jpg). The preview film for the unreleased build lives in the same
folder and gets its own section, never a release card or a download link.
"""
from html import escape
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
from grin.i18n import LANGUAGES, RELEASE_UI

R = "https://github.com/meunomenaoemarcelo/grin-buddy"
# The development build shown apart from the releases. It has no tag, no
# release notes and no download on GitHub, so the page links to none of them.
PREVIEW = dict(tag="v0.3.0.dev1", en=[
    "Review history: /history resolves or reopens notes across cuts of the same project.",
    "Preflight: grin preflight uses your local FFmpeg to flag possible black frames, silence and frozen picture. Check each passage by eye and ear.",
    "A short /tour for people who open GRIN for the first time.",
    "Premiere and Resolve scripts that add markers only after you confirm. They still need testing in the editors."],
 pt=[
    "Histórico de revisões: /history resolve ou reabre notas entre cortes do mesmo projeto.",
    "Checagem antes da entrega: grin preflight usa o FFmpeg do seu computador para apontar possíveis quadros pretos, silêncios e imagem congelada. Confira cada trecho no olho e no ouvido.",
    "Um /tour curto para quem abre o GRIN pela primeira vez.",
    "Scripts do Premiere e do Resolve que só adicionam marcadores depois que você confirma. Eles ainda precisam ser testados nos editores."])
CSS = """:root{color-scheme:dark;--bg:#0c1110;--field:#17211e;--line:#364c43;--text:#e6eee9;--soft:#a9bbb2;--green:#79dfa4;--amber:#ffcc78}
*{box-sizing:border-box}html{scroll-behavior:smooth}
body{margin:0;background:var(--bg);color:var(--text);font:17px/1.65 "Cascadia Mono",ui-monospace,Consolas,Menlo,"DejaVu Sans Mono",monospace}
.page{max-width:1120px;margin:auto;padding:24px 24px 72px}
nav{display:flex;flex-wrap:wrap;gap:8px 24px;justify-content:flex-end}
a{color:var(--green);text-underline-offset:4px}a:focus-visible,summary:focus-visible,video:focus-visible{outline:2px solid var(--green);outline-offset:4px}
.hero{display:grid;grid-template-columns:minmax(0,1fr) 340px;gap:64px;align-items:center;margin:24px 0 88px}
.frog{margin:0 0 28px;color:var(--green);font-size:24px;line-height:1.22}
h1{font-size:clamp(28px,4vw,42px);line-height:1.2;margin:0 0 20px;text-wrap:balance}
h2{font-size:25px;line-height:1.3;margin:0 0 16px;color:var(--green);text-wrap:balance}
p{margin:0 0 16px;max-width:62ch}.soft{color:var(--soft)}
.go{display:inline-block;margin:12px 20px 0 0;padding:12px 20px;background:#1b3529;border:1px solid var(--green);font-weight:700;text-decoration:none}.go:hover{background:#20362d}
video{display:block;width:100%;height:auto;aspect-ratio:9/16;border:1px solid var(--line);background:#000}
section{margin:0 0 72px}
.two{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:40px 56px}
.two h3{margin:0 0 8px;font-size:18px}.two p{margin:0}
pre.code{margin:0 0 16px;padding:18px 20px;background:var(--field);border:1px solid var(--line);font-size:15px;white-space:pre-wrap;overflow-wrap:anywhere}
.shot{display:block;max-width:100%;height:auto;border:1px solid var(--line)}
table{width:100%;border-collapse:collapse;font-size:15px}td{padding:12px 16px 12px 0;border-top:1px solid var(--line);vertical-align:top}td:first-child{width:36%}
footer{border-top:1px solid var(--line);padding-top:24px;color:var(--soft);font-size:15px}footer p{max-width:none}
@media(max-width:820px){.hero,.two{grid-template-columns:minmax(0,1fr);gap:36px}.hero{margin-bottom:64px}.hero video{max-width:340px;margin:auto}td{display:block;padding-right:0}td:first-child{width:auto;padding-bottom:0;font-weight:700}td+td{border:0;padding-top:2px}}
.release{display:grid;gap:24px;align-items:center;border-top:1px solid var(--line);padding:28px 0}
.release:has(video){grid-template-columns:minmax(0,1fr) 252px;gap:48px}
.release video{max-width:252px;margin:auto}
.release h3{margin:0;font-size:21px}.release time{color:var(--amber);font-size:15px}
.release ul{padding-left:1.2em;max-width:65ch;margin:14px 0 20px}
.release li+li{margin-top:8px}.release li::marker{color:var(--green)}
.links{display:flex;gap:8px 24px;flex-wrap:wrap}
.badge{display:inline-block;margin:0 0 12px;padding:2px 10px;border:1px solid var(--amber);color:var(--amber);font-size:14px}
.skip{position:absolute;left:-9999px}.skip:focus{left:24px;top:8px;padding:8px 12px;background:var(--bg)}
@media(max-width:740px){.release:has(video){grid-template-columns:minmax(0,1fr);gap:24px}}
@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}}"""
EN = dict(lang="en", other="pt.html", other_name="Português", other_lang="pt-BR", video="en", title="GRIN: the desktop frog for video editors and AI agents",
 desc="A free, open source frog that watches your exports, remembers where you stopped and turns what you say into timeline markers.",
 h1="The desktop frog that helps video editors and their AI agents",
 lead="GRIN sits in the corner of your screen. It watches your exports, remembers where you stopped, and turns what you say about a cut into markers on the timeline.",
 get="Install GRIN", code="See the code", free="Free, open source, and it runs on your computer. No account.", video_label="One-minute video: GRIN introduces itself",
 does="What it does", items=[
 ("Tells you when the export is done", "Go make coffee. ffmpeg, Blender and scripts show a percentage. GRIN tells you when files in watched folders stop growing."),
 ("Remembers where you stopped", "Drop a project folder on the frog. When you eject it, GRIN asks where you stopped and tells you next time."),
 ("Turns your voice into markers", "Watch your cut and say “this shot is too long”. The note lands at that moment, even if you pause or go back."),
 ("Gives your AI a place to talk", "Claude Code, Codex and others can show what they are doing, ask you a question with buttons, and read your notes.")],
 alt="The GRIN window showing jobs, a project, the review tab and a question from an agent", install="Install", exe=f"<b>Windows, without Python:</b> download <code>GRIN-windows.zip</code> from the <a href=\"{R}/releases/latest\">latest release</a>, unzip it and open <code>grin.exe</code>. Voice notes are included.",
 need='<b>Python installation:</b> with <a href="https://www.python.org/downloads/">Python 3.10 or newer</a>, run these commands in a terminal:',
 voice="The part in brackets installs the speech recognizer. Leave it out if you would rather type your notes.", connect="Connect your AI agent", connect_p="Then ask it: “Read my GRIN notes and make a list of cuts.”",
 honest="What we tested", rows=[("Windows 11", "This is where GRIN was made."), ("macOS and Linux", "Written to work there, but nobody has tried it yet."),
 ("DaVinci Resolve", "Tested EDL markers and folder monitoring in Free 21.1.1. Lua scripts lack file access there."), ("Premiere", "Tested XML markers in a new sequence and folder monitoring in Premiere Pro 2022.")],
 tell=f'Tried it? <a href="{R}/issues">Tell me what broke</a>.', never="What it will not do", never_p="GRIN does not delete, move or change your files, and it sends nothing anywhere. The speech model is downloaded once. An AI agent you connect can read your notes and may send them to its own company. And nothing blinks.",
 foot=f'Made by <a href="https://github.com/meunomenaoemarcelo">meunomenaoemarcelo</a> with Claude and Codex. <a href="{R}/blob/main/LICENSE">MIT license</a>. Not affiliated with Adobe, Blackmagic Design, Anthropic or OpenAI.', readme=R + "#readme",
 skip="Skip to content", preview_nav="Preview", preview_h="In development: {}", preview_badge="Not released",
 preview_p="These features are not in any release yet. The downloads on this page do not include them, and this preview has no download.",
 preview_video="Preview of GRIN {}, not released")
PT = dict(lang="pt-BR", other="./", other_name="English", other_lang="en", video="pt", title="GRIN: o sapinho que ajuda editores de vídeo e IAs",
 desc="Um sapinho grátis e open source que vigia seus exports, lembra onde você parou e transforma a sua fala em marcadores na timeline.",
 h1="O sapinho que ajuda quem edita vídeo e as suas IAs",
 lead="O GRIN fica no canto da tela. Ele vigia os seus exports, lembra onde você parou e transforma o que você fala sobre o corte em marcadores na timeline.",
 get="Instalar o GRIN", code="Ver o código", free="Grátis, open source e roda no seu computador. Sem conta.", video_label="Vídeo de um minuto: o GRIN se apresenta",
 does="O que ele faz", items=[
 ("Avisa quando o export acaba", "Vai fazer um café. ffmpeg, Blender e scripts mostram a porcentagem. Nas pastas vigiadas, o GRIN avisa quando o arquivo para de crescer."),
 ("Lembra onde você parou", "Solte a pasta do projeto no sapo. Quando você ejeta, o GRIN pergunta onde você parou e te conta na próxima vez."),
 ("Transforma a fala em marcador", "Assista ao corte e diga “esse plano tá longo”. A nota cai naquele momento, mesmo se você pausar ou voltar."),
 ("Dá à sua IA um lugar para falar", "Claude Code, Codex e outros mostram o que estão fazendo, fazem perguntas com botões e leem as suas notas.")],
 alt="A janela do GRIN com trabalhos, um projeto, a aba de revisão e uma pergunta de um agente", install="Instalar", exe=f"<b>Windows, sem Python:</b> baixe o <code>GRIN-windows.zip</code> da <a href=\"{R}/releases/latest\">última versão</a>, descompacte e abra o <code>grin.exe</code>. As notas de voz já vêm junto.",
 need='<b>Instalação com Python:</b> com <a href="https://www.python.org/downloads/">Python 3.10 ou mais novo</a>, rode no terminal:',
 voice="A parte entre colchetes instala o reconhecimento de fala. Tire se você prefere digitar as notas.", connect="Conectar a sua IA", connect_p="Depois peça: “Leia as minhas notas do GRIN e faça uma lista de cortes.”",
 honest="O que testamos", rows=[("Windows 11", "É onde o GRIN foi feito."), ("macOS e Linux", "Escrito para funcionar lá, mas ninguém testou ainda."),
 ("DaVinci Resolve", "EDL e pasta vigiada testados na versão gratuita 21.1.1. Os scripts Lua não têm acesso a arquivos nessa versão."), ("Premiere", "Marcadores por XML em uma nova sequência e pasta vigiada testados no Premiere Pro 2022.")],
 tell=f'Testou? <a href="{R}/issues">Me conta o que quebrou</a>.', never="O que ele não faz", never_p="O GRIN não apaga, move nem muda os seus arquivos, e não envia nada para lugar nenhum. O modelo de voz é baixado uma vez. Uma IA que você conectar consegue ler as suas notas e pode enviá-las para a empresa dela. E nada pisca.",
 foot=f'Feito por <a href="https://github.com/meunomenaoemarcelo">meunomenaoemarcelo</a> com Claude e Codex. <a href="{R}/blob/main/LICENSE">Licença MIT</a>. Sem vínculo com Adobe, Blackmagic Design, Anthropic ou OpenAI.', readme=R + "/blob/main/README.pt-BR.md",
 skip="Pular para o conteúdo", preview_nav="Prévia", preview_h="Em desenvolvimento: {}", preview_badge="Ainda não lançado",
 preview_p="Estes recursos ainda não estão em nenhuma versão. Os downloads desta página não os incluem, e esta prévia não tem download.",
 preview_video="Prévia do GRIN {}, ainda não lançado")


def film(root, tag, lang, label):
    """The film for one tag and language, or "" when its mp4 is missing.

    The poster is optional, so a missing jpg never becomes a broken link.
    Films never autoplay and load nothing until the person presses play.
    """
    base = f"media/grin-{tag}-{lang}"
    if not (root / f"{base}.mp4").is_file():
        return ""
    poster = f' poster="{base}.jpg"' if (root / f"{base}.jpg").is_file() else ""
    return f"""<video controls playsinline preload="none"{poster}
 aria-label="{escape(label)}" width="720" height="1280" src="{base}.mp4"></video>"""


def card(r, lang, ui, root=ROOT):
    tag = r["tag"]
    date = r["date"][:10]
    shown = "/".join(date.split("-")[::-1]) if lang == "pt" else date
    changes = "".join(f"<li>{escape(s)}</li>" for s in r[lang])
    download = (f"{R}/releases/download/{tag}/GRIN-windows.zip" if r["windows"]
                else f"{R}/archive/refs/tags/{tag}.zip")
    label = ui["windows" if r["windows"] else "source"]
    video = film(root, tag, lang, ui["video"].format(tag))
    title = escape(r["title"])
    if tag not in title:
        title = title.replace(tag[1:], tag) if tag[1:] in title else f"{title} · {tag}"
    return f"""<article class="release" id="{tag}"><div>
<time datetime="{date}">{shown}</time><h3>{title}</h3>
<ul class="soft">{changes}</ul>
<div class="links"><a href="{R}/releases/tag/{tag}">{ui['notes']}</a>
<a href="{download}">{label} ↓</a></div></div>{video}</article>"""


def version(tag):
    """(0, 3, 0) for v0.3.0 and v0.3.0.dev1; None for anything else."""
    found = re.fullmatch(r"v(\d+)\.(\d+)\.(\d+)(?:\.dev\d+)?", tag)
    return tuple(map(int, found.groups())) if found else None


def preview(d, releases, root=ROOT):
    """The unreleased build: shown only with its film, and only until a release
    of the same version or a newer one is published."""
    lang, tag = d["video"], PREVIEW["tag"]
    video = film(root, tag, lang, d["preview_video"].format(tag[1:]))
    base = version(tag)
    if not video or any((version(r["tag"]) or (0,)) >= base for r in releases):
        return ""
    changes = "".join(f"<li>{escape(s)}</li>" for s in PREVIEW[lang])
    return f"""<section id="preview" aria-labelledby="preview-h"><h2 id="preview-h">{d['preview_h'].format(tag[1:])}</h2>
<article class="release"><div>
<p class="badge">{d['preview_badge']}</p>
<p>{d['preview_p']}</p>
<ul class="soft">{changes}</ul></div>{video}</article>
</section>
"""


def page(d, releases, root=ROOT):
    lang = d["video"]
    ui = {k: pair[LANGUAGES.index(lang)] for k, pair in RELEASE_UI.items()}
    cards = "\n".join(card(r, lang, ui, root) for r in releases)
    early = preview(d, releases, root)
    early_nav = f'<a href="#preview">{d["preview_nav"]}</a>' if early else ""
    items = "\n".join(f"<div><h3>{a}</h3><p class=\"soft\">{b}</p></div>" for a, b in d["items"])
    rows = "\n".join(f"<tr><td>{a}</td><td class=\"soft\">{b}</td></tr>" for a, b in d["rows"])
    site = "https://meunomenaoemarcelo.github.io/grin-buddy/"
    return f"""<!doctype html>
<html lang="{d['lang']}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{d['title']}</title>
<meta name="description" content="{d['desc']}">
<meta property="og:title" content="{d['title']}">
<meta property="og:description" content="{d['desc']}">
<meta property="og:image" content="{site}media/window.png">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' fill='%230c1110'/%3E%3Cg fill='none' stroke='%2379dfa4' stroke-width='2.5'%3E%3Ccircle cx='9' cy='12' r='5'/%3E%3Ccircle cx='23' cy='12' r='5'/%3E%3Cpath d='M8 22q8 6 16 0'/%3E%3C/g%3E%3C/svg%3E">
<style>{CSS}</style>
</head>
<body>
<a class="skip" href="#main">{d['skip']}</a>
<div class="page">
<nav><a href="#releases">{ui['heading']}</a>{early_nav}<a href="{d['other']}" lang="{d['other_lang']}" hreflang="{d['other_lang']}">{d['other_name']}</a><a href="{R}">GitHub</a></nav>
<main id="main">
<div class="hero">
<div>
<pre class="frog" aria-hidden="true">  (o)_(o)
 (  \\_/  )
 /|     |\\
(_/'---'\\_)</pre>
<h1>{d['h1']}</h1>
<p>{d['lead']}</p>
<p class="soft">{d['free']}</p>
<a class="go" href="#install">{d['get']}</a><a href="{R}">{d['code']}</a>
</div>
<video controls playsinline preload="none" poster="media/poster-{d['video']}.jpg" aria-label="{d['video_label']}" width="720" height="1280" src="media/grin-{d['video']}.mp4"></video>
</div>
<section><h2>{d['does']}</h2><div class="two">
{items}
</div></section>
<section><img class="shot" src="media/window.png" alt="{d['alt']}" loading="lazy"></section>
<section id="install"><h2>{d['install']}</h2>
<p>{d['exe']}</p>
<p>{d['need']}</p>
<pre class="code">pip install "grin-buddy[voice] @ {R}/archive/refs/tags/{releases[0]['tag']}.zip"
grin</pre>
<p class="soft">{d['voice']}</p></section>
<section><h2>{d['connect']}</h2>
<pre class="code">claude mcp add grin -- grin mcp
codex mcp add grin -- grin mcp</pre>
<p>{d['connect_p']}</p></section>
<section><h2>{d['honest']}</h2><table>
{rows}
</table><p style="margin-top:20px">{d['tell']}</p></section>
<section><h2>{d['never']}</h2><p>{d['never_p']}</p></section>
{early}<section id="releases" aria-labelledby="releases-h"><h2 id="releases-h">{ui['heading']}</h2>
{cards}
</section>
</main>
<footer><p>{d['foot']}</p></footer>
</div>
</body>
</html>
"""


def build(root=ROOT):
    """Both pages as {"index": html, "pt": html}, read from root/releases.json."""
    releases = json.loads((root / "releases.json").read_text("utf8"))
    return {name: page(d, releases, root) for name, d in (("index", EN), ("pt", PT))}


def main(root=ROOT):
    for name, html in build(root).items():
        (root / f"{name}.html").write_text(html, "utf8", newline="\n")


if __name__ == "__main__":
    main()
