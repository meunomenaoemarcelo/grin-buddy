"""Writes index.html (en) and pt.html from one template: python docs/make_site.py"""
from pathlib import Path
R = "https://github.com/meunomenaoemarcelo/grin-buddy"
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
@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}}"""
EN = dict(lang="en", other="pt.html", other_name="Português", other_lang="pt-BR", video="en", title="GRIN: the desktop frog for video editors and AI agents",
 desc="A free, open source frog that watches your exports, remembers where you stopped and turns what you say into timeline markers.",
 h1="The desktop frog that helps video editors and their AI agents",
 lead="GRIN sits in the corner of your screen. It watches your exports, remembers where you stopped, and turns what you say about a cut into markers on the timeline.",
 get="Install GRIN", code="See the code", free="Free, open source, and it runs on your computer. No account.", video_label="One-minute video: GRIN introduces itself",
 does="What it does", items=[
 ("Tells you when the export is done", "Go make coffee. ffmpeg, Blender, scripts and Resolve show a percentage. Premiere and the others show when they finish."),
 ("Remembers where you stopped", "Drop a project folder on the frog. When you eject it, GRIN asks where you stopped and tells you next time."),
 ("Turns your voice into markers", "Watch your cut and say “this shot is too long”. The note lands at that moment, even if you pause or go back."),
 ("Gives your AI a place to talk", "Claude Code, Codex and others can show what they are doing, ask you a question with buttons, and read your notes.")],
 alt="The GRIN window showing jobs, a project, the review tab and a question from an agent", install="Install", exe=f"<b>Windows, without Python:</b> download <code>GRIN-windows.zip</code> from the <a href=\"{R}/releases/latest\">latest release</a>, unzip it and open <code>grin.exe</code>. Voice notes are included.",
 need='<b>Python installation:</b> with <a href="https://www.python.org/downloads/">Python 3.10 or newer</a>, run these commands in a terminal:',
 voice="The part in brackets installs the speech recognizer. Leave it out if you would rather type your notes.", connect="Connect your AI agent", connect_p="Then ask it: “Read my GRIN notes and make a list of cuts.”",
 honest="What to expect from version 0.1", rows=[("Windows 11", "This is where GRIN was made."), ("macOS and Linux", "Written to work there, but nobody has tried it yet."),
 ("DaVinci Resolve", "Made to work with the free version too, from a script inside Resolve. Not yet tried in a real render."), ("Premiere", "Markers arrive as a new sequence, not yet tried inside Premiere. Exports show no percentage.")],
 tell=f'Tried it? <a href="{R}/issues">Tell me what broke</a>.', never="What it will not do", never_p="GRIN does not delete, move or change your files, and it sends nothing anywhere. The speech model is downloaded once. An AI agent you connect can read your notes and may send them to its own company. And nothing blinks.",
 foot=f'Made by <a href="https://github.com/meunomenaoemarcelo">meunomenaoemarcelo</a> with Claude and Codex. <a href="{R}/blob/main/LICENSE">MIT license</a>. Not affiliated with Adobe, Blackmagic Design, Anthropic or OpenAI.', readme=R + "#readme")
PT = dict(lang="pt-BR", other="./", other_name="English", other_lang="en", video="pt", title="GRIN: o sapinho que ajuda editores de vídeo e IAs",
 desc="Um sapinho grátis e open source que vigia seus exports, lembra onde você parou e transforma a sua fala em marcadores na timeline.",
 h1="O sapinho que ajuda quem edita vídeo e as suas IAs",
 lead="O GRIN fica no canto da tela. Ele vigia os seus exports, lembra onde você parou e transforma o que você fala sobre o corte em marcadores na timeline.",
 get="Instalar o GRIN", code="Ver o código", free="Grátis, open source e roda no seu computador. Sem conta.", video_label="Vídeo de um minuto: o GRIN se apresenta",
 does="O que ele faz", items=[
 ("Avisa quando o export acaba", "Vai fazer um café. ffmpeg, Blender, scripts e Resolve mostram a porcentagem. O Premiere e os outros mostram quando terminam."),
 ("Lembra onde você parou", "Solte a pasta do projeto no sapo. Quando você ejeta, o GRIN pergunta onde você parou e te conta na próxima vez."),
 ("Transforma a fala em marcador", "Assista ao corte e diga “esse plano tá longo”. A nota cai naquele momento, mesmo se você pausar ou voltar."),
 ("Dá à sua IA um lugar para falar", "Claude Code, Codex e outros mostram o que estão fazendo, fazem perguntas com botões e leem as suas notas.")],
 alt="A janela do GRIN com trabalhos, um projeto, a aba de revisão e uma pergunta de um agente", install="Instalar", exe=f"<b>Windows, sem Python:</b> baixe o <code>GRIN-windows.zip</code> da <a href=\"{R}/releases/latest\">última versão</a>, descompacte e abra o <code>grin.exe</code>. As notas de voz já vêm junto.",
 need='<b>Instalação com Python:</b> com <a href="https://www.python.org/downloads/">Python 3.10 ou mais novo</a>, rode no terminal:',
 voice="A parte entre colchetes instala o reconhecimento de fala. Tire se você prefere digitar as notas.", connect="Conectar a sua IA", connect_p="Depois peça: “Leia as minhas notas do GRIN e faça uma lista de cortes.”",
 honest="O que esperar da versão 0.1", rows=[("Windows 11", "É onde o GRIN foi feito."), ("macOS e Linux", "Escrito para funcionar lá, mas ninguém testou ainda."),
 ("DaVinci Resolve", "Feito para funcionar também na versão grátis, por um script dentro do Resolve. Ainda não testado em um render real."), ("Premiere", "Os marcadores chegam em uma sequência nova, ainda não testada dentro do Premiere. O export não mostra porcentagem.")],
 tell=f'Testou? <a href="{R}/issues">Me conta o que quebrou</a>.', never="O que ele não faz", never_p="O GRIN não apaga, move nem muda os seus arquivos, e não envia nada para lugar nenhum. O modelo de voz é baixado uma vez. Uma IA que você conectar consegue ler as suas notas e pode enviá-las para a empresa dela. E nada pisca.",
 foot=f'Feito por <a href="https://github.com/meunomenaoemarcelo">meunomenaoemarcelo</a> com Claude e Codex. <a href="{R}/blob/main/LICENSE">Licença MIT</a>. Sem vínculo com Adobe, Blackmagic Design, Anthropic ou OpenAI.', readme=R + "/blob/main/README.pt-BR.md")


def page(d):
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
<div class="page">
<nav><a href="{d['other']}" lang="{d['other_lang']}" hreflang="{d['other_lang']}">{d['other_name']}</a><a href="{R}">GitHub</a></nav>
<main>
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
<pre class="code">pip install "grin-buddy[voice] @ {R}/archive/refs/tags/v0.1.1.zip"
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
</main>
<footer><p>{d['foot']}</p></footer>
</div>
</body>
</html>
"""


for name, d in (("index", EN), ("pt", PT)):
    (Path(__file__).parent / f"{name}.html").write_text(page(d), "utf8", newline="\n")
