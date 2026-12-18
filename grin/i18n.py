"""Every sentence a person reads, in English and Portuguese. To add a language, add one column."""
import locale

from grin import store

LANGUAGES = ("en", "pt")
RELEASE_UI = {
    "heading": ("Releases", "Novidades"),
    "notes": ("Release notes", "Notas da versão"),
    "windows": ("Windows ZIP", "ZIP para Windows"),
    "source": ("Source ZIP", "Código-fonte em ZIP"),
    "video": ("What’s new in GRIN {}", "Novidades do GRIN {}"),
}

# Earlier GitHub releases predate the bilingual notes format.
RELEASES = {
    "v0.2.0": (
        ["GRIN can find 20 media apps locally. You choose which features to enable.",
         "Turn review notes into Audacity labels and track HandBrakeCLI conversions by percentage.",
         "An optional Blender script tells you when a render finishes or gets canceled."],
        ["O GRIN detecta 20 apps de mídia no computador. Você escolhe o que ativar.",
         "Transforme notas em rótulos do Audacity e acompanhe a porcentagem das conversões no HandBrakeCLI.",
         "Um script opcional do Blender avisa quando o render termina ou é cancelado."]),
    "v0.1.2": (
        ["Premiere XML now specifies square pixels.",
         "We verified markers at 24 fps and watched exports in Premiere Pro 2022 and Resolve Free 21.1.1."],
        ["O XML do Premiere agora indica pixels quadrados.",
         "Testamos marcadores a 24 fps e o monitoramento de exports no Premiere Pro 2022 e no Resolve Free 21.1.1."]),
    "v0.1.1": (
        ["On Windows, unzip GRIN and run it without installing Python.",
         "GRIN warns you if the keyboard shortcut is unavailable."],
        ["No Windows, descompacte o GRIN e abra sem instalar Python.",
         "O GRIN avisa se o atalho de teclado estiver indisponível."]),
    "v0.1.0": (
        ["The first public release tracks exports and remembers where you stopped.",
         "Turn voice notes into timeline markers and share them with your AI agent."],
        ["A primeira versão pública acompanha exports e lembra onde você parou.",
         "Transforme notas de voz em marcadores na timeline e compartilhe as notas com sua IA."]),
}

RELEASE_VIDEO = {
    "intro": ("I can now find *20 media apps*|on your computer.", "Agora eu encontro *20 apps*|de mídia no seu computador."),
    "consent": ("I found *Premiere* and *Blender*.|Turn on extra features?", "Achei *Premiere* e *Blender*.|Quer ativar os extras?"),
    "labels": ("Import my TXT file to turn|notes into *Audacity labels*.", "Importe meu TXT no *Audacity*|e as notas viram *rótulos*."),
    "convert": ("Run *HandBrakeCLI* with me.|I’ll track the conversion.", "Rode o *HandBrakeCLI* comigo.|Eu mostro a *porcentagem*."),
    "render": ("With my *Blender* script,|I tell you when a render|*finishes* or gets *canceled*.", "Com meu script no *Blender*,|aviso se o render *terminou*|ou foi *cancelado*."),
    "end": ("Type */apps* in GRIN.|You choose what to enable.", "Digite */apps* no GRIN.|Você escolhe o que ativar."),
    "found": ("Premiere and Blender", "Premiere e Blender"),
    "sound": ("Lower music", "Baixar música"),
    "cut": ("Trim pause", "Cortar pausa"),
    "track": ("Audacity · Label track", "Audacity · Faixa de rótulos"),
    "finished": ("Render complete", "Render concluído"),
}

WORDS = {
    "no_saved_review": ("Save a review first.", "Salve uma revisão primeiro."),
    "invalid_review": ("Invalid review.", "Revisão inválida."),
    "sheet_rating": ("Photo ID    Rating    Note", "ID da foto    Classificação    Nota"),
    "sheet_layer": ("Document    Layer    Note", "Documento    Camada    Nota"),
    "sheet_artboard": ("Document    Artboard    Note", "Documento    Prancheta    Nota"),
    "sheet_frames": ("Video seconds    Frame from zero ({0} fps)    Note",
                     "Segundos do vídeo    Quadro desde zero ({0} fps)    Nota"),
    "sheet_tc": ("Video seconds    Non-drop TC ({0} fps, start {1})    Note",
                 "Segundos do vídeo    TC sem drop-frame ({0} fps, início {1})    Nota"),
    "sheet_seconds": ("Seconds from video start    Note", "Segundos desde o início do vídeo    Nota"),
    "catalog": ("list adapter IDs and output filters", "listar IDs e filtros de saída"),
    "watch_app": ("watch a local export folder for an app", "vigiar a pasta local de saída de um app"),
    "stop_app": ("stop watching this app folder", "parar de vigiar a pasta deste app"),
    "notes_app": ("export the latest review once", "exportar a última revisão uma vez"),
    "bad_hotkey": ("Use a hotkey like ctrl+alt+g.", "Use um atalho como ctrl+alt+g."),
    "config_read_failed": ("Could not read config.json. Settings were preserved.",
                           "Não foi possível ler config.json. As configurações foram mantidas."),
    "bad_character": ("Unsupported character U+{0:04X}.", "Caractere incompatível U+{0:04X}."),
    "names_taken": ("Choose a different project name.", "Escolha outro nome para o projeto."),
    "review_busy": ("Finish the current review first.", "Termine a revisão atual primeiro."),
    "bad_folder": ("Choose a local folder using its full path, without links.",
                   "Escolha uma pasta local com caminho completo, sem links."),
    "stable": ("File stable", "Arquivo estável"),
    "removed": ("File disappeared", "Arquivo desapareceu"),
    "app_obs": ("OBS Studio · Recording events via Python", "OBS Studio · Eventos de gravação via Python"),
    "obs_path": ("show the optional OBS script path", "mostrar caminho do script opcional do OBS"),
    "obs_name": ("OBS recording", "Gravação do OBS"),
    "obs_stop": ("Recording stopped", "Gravação encerrada"),
    "obs_unload": ("Monitoring stopped", "Observação interrompida"),
    "paused": ("Paused", "Em pausa"),
    "profiles": ("Export folders and notes", "Pastas de saída e notas"),
    "stop_folder": ("Stop watching", "Parar de vigiar"),
    "new_sheet": ("Export last review", "Exportar última revisão"),
    "fps_range": ("FPS must be between 1 and 240.", "O FPS precisa estar entre 1 e 240."),
    "start_nondrop": ("Use a non-drop start timecode such as 01:00:00:00.",
                      "Use um timecode inicial sem drop-frame, como 01:00:00:00."),
    "label_time": ("Invalid label time", "Tempo de rótulo inválido"),
    "no_adapters": ("No compatible apps found.", "Nenhum app compatível encontrado."),
    "c_apps": ("Applications", "Aplicativos"),
    "lookup": ("Find apps", "Procurar apps"),
    "manual_apps": ("Choose manually", "Escolher à mão"),
    "app_scope": ("Search installed app names, standard folders and PATH locally. No projects are opened.",
                  "Consultar nomes instalados, pastas comuns e PATH localmente. Nenhum projeto será aberto."),
    "found_profiles": ("Found {0}.", "Achei {0}."),
    "optional_apps": ("Enable additional features?", "Ativar funções extras?"),
    "app_audacity": ("Audacity · Save review labels as TXT", "Audacity · Salvar rótulos em TXT na revisão"),
    "app_handbrake": ("HandBrakeCLI · Show % in grin run", "HandBrakeCLI · Mostrar % no grin run"),
    "app_blender": ("Blender · Report render end or cancellation", "Blender · Avisar ao terminar ou cancelar"),
    "bridge": ("Optional GRIN script via -P. Reads render events and writes local progress. Omit -P and restart to remove.",
               "Script opcional do GRIN via -P. Lê eventos de render e grava progresso local. Para remover, reinicie sem -P."),
    "enable_apps": ("Enable selected", "Ativar selecionados"),
    "disable": ("Disable", "Desativar"),
    "no_cli": ("HandBrakeCLI missing. The GUI alone cannot report progress.",
               "Falta o HandBrakeCLI. A interface gráfica sozinha não informa o progresso."),
    "hb_enable": ("Enable HandBrakeCLI in /apps first.", "Ative o HandBrakeCLI em /apps primeiro."),
    "hb_output": ("Use -o with a new output file.", "Use -o com um arquivo de saída novo."),
    "hb_pass": ("Pass {0}/{1}", "Passagem {0}/{1}"),
    "hb_failed": ("Conversion failed or stopped", "Conversão falhou ou foi interrompida"),
    "cancelled": ("Cancelled", "Cancelado"),
    "blender_name": ("Blender render", "Render do Blender"),
    "blender_path": ("show the optional Blender script path", "mostrar caminho do script opcional do Blender"),
    "apps_help": ("list locally detected media apps", "listar aplicativos de mídia detectados neste computador"),
    "apps_empty": ("No media apps detected.", "Nenhum aplicativo de mídia detectado."),
    "now": ("Now", "Agora"), "project": ("Project", "Projeto"), "review": ("Review", "Modo Visão"),
    "nothing": ("Nothing running", "Nada rodando"), "left": ("~{0} left", "faltam ~{0}"),
    "since": ("{0} so far", "há {0}"), "stale": ("no news for {0}", "sem notícia há {0}"),
    "done": ("done", "pronto"), "failed": ("failed", "falhou"), "dismiss": ("Dismiss", "Dispensar"),
    "free": ("{0} {1} GB free", "{0} {1} GB livres"), "sent_by": ("question from {0}", "pergunta de {0}"),
    "more": ("+{0} more", "+{0}"),
    "welcome": ("Hi! I'm GRIN.", "Oi! Eu sou o GRIN."),
    "setup_1": ("Which folder do your exports go to?", "Em que pasta caem os seus exports?"),
    "setup_2": ("I report when a video file stabilizes.", "Aviso quando o arquivo de vídeo estabilizar."),
    "choose": ("Choose folder", "Escolher pasta"), "skip": ("Not now", "Agora não"),
    "folder_added": ("Watching {0}", "Vigiando {0}"),
    "empty_1": ("No cartridge inserted.", "Nenhum cartucho encaixado."),
    "empty_2": ("Drop a project folder here.", "Solte a pasta de um projeto aqui."),
    "empty_2b": ("Choose a project folder.", "Escolha a pasta de um projeto."),
    "stopped": ("Stopped at", "Parou em"), "next": ("Next", "Próximo"), "decided": ("Decided", "Decidido"),
    "file": ("Current file", "Versão atual"), "missing": ("Folder not found", "Não encontrei a pasta"),
    "open_folder": ("Open folder", "Abrir pasta"), "open_project": ("Open project", "Abrir projeto"),
    "eject": ("Eject", "Ejetar"), "others": ("Other cartridges", "Outros cartuchos"),
    "where": ("Where did you stop?", "Onde você parou?"),
    "where_hint": ("Type it below. Enter saves and ejects.", "Escreva abaixo. Enter guarda e ejeta."),
    "eject_anyway": ("Eject without a note", "Ejetar sem anotar"), "cancel": ("Cancel", "Cancelar"),
    "inserted": ("{0} inserted", "{0} encaixado"), "ejected": ("Ejected. See you!", "Ejetado. Até logo!"),
    "saved": ("Noted.", "Anotado."),
    "busy": ("Another GRIN window is saving this. Try again in a moment.",
             "Outra janela do GRIN está salvando isso. Tente de novo em instantes."),
    "hotkey_taken": ("{0} is unavailable. Try grin set hotkey {1} and restart GRIN.",
                     "{0} indisponível. Tente grin set hotkey {1} e reinicie o GRIN."),
    "review_1": ("Watch your cut and say what to change.", "Assista ao corte e fale o que mudar."),
    "review_2": ("Your notes become timeline markers.", "As notas viram marcadores na timeline."),
    "pick_video": ("Choose video", "Escolher vídeo"), "open_review": ("Open the page", "Abrir a página"),
    "review_open": ("Review open in the browser", "Revisão aberta no navegador"),
    "last_review": ("Last review", "Última revisão"), "notes": ("{0} notes", "{0} notas"),
    "open_notes": ("Open notes folder", "Abrir pasta das notas"),
    "no_whisper": ("Voice notes need: pip install faster-whisper", "Voz precisa de: pip install faster-whisper"),
    "unknown": ("I don't know that one. Type /", "Esse eu não conheço. Digite /"),
    "focus_on": ("Focus on. I'll be quiet.", "Foco ligado. Fico quieto."), "focus_off": ("Focus off.", "Foco desligado."),
    "resolve_ok": ("Scripts copied. They need Lua file access. In Resolve Free 21.1.1 use EDL and /watch.",
                   "Scripts copiados. Eles precisam de acesso a arquivos via Lua. No Resolve Free 21.1.1 use EDL e /watch."),
    "resolve_no_read": ("Resolve blocks Lua file access. Import markers-resolve.edl from the timeline menu.",
                        "O Resolve bloqueia arquivos no Lua. Importe markers-resolve.edl pelo menu da timeline."),
    "resolve_no_write": ("Resolve blocks Lua file access. Use /watch in GRIN to monitor the export folder.",
                         "O Resolve bloqueia arquivos no Lua. Use /watch no GRIN para vigiar a pasta de exportação."),
    "quit": ("Quit", "Sair"), "minimize": ("Minimize", "Minimizar"),
    "toast_ok": ("GRIN: done", "GRIN: pronto"), "toast_error": ("GRIN: failed", "GRIN: falhou"),
    "c_next": ("what to do next", "o que fazer depois"), "c_decided": ("write down a decision", "guardar uma decisão"),
    "c_stopped": ("where you stopped", "onde você parou"), "c_load": ("insert a project", "encaixar um projeto"),
    "c_eject": ("remove the cartridge", "tirar o cartucho"), "c_review": ("review a video", "revisar um vídeo"),
    "c_watch": ("watch an export folder", "vigiar uma pasta de exports"),
    "c_resolve": ("connect DaVinci Resolve", "conectar o DaVinci Resolve"),
    "c_focus": ("quiet mode", "modo quieto"), "c_language": ("mudar para português", "switch to English"),
}
WEB = {
    "saving": ("Saving notes...", "Salvando notas..."),
    "title": ("Review", "Modo Visão"), "intro": ("Watch your cut and say out loud what to change. GRIN writes each "
              "note with the right time.", "Assista ao corte e fale em voz alta o que mudar. O GRIN anota tudo com o "
              "tempo certo."),
    "record": ("Start reviewing", "Começar a revisar"), "typed_only": ("Type only, no microphone", "Só digitar, sem microfone"),
    "stop": ("Stop and see notes", "Parar e ver as notas"), "placeholder": ("Type a note and press Enter",
              "Digite uma nota e aperte Enter"),
    "listening": ("Listening", "Ouvindo"), "typing": ("Typing only", "Só digitando"),
    "transcribing": ("Writing down what you said...", "Escrevendo o que você falou..."),
    "first_time": ("The first time takes longer: the speech model is downloaded once.",
                   "Na primeira vez demora mais: o modelo de voz é baixado uma vez só."),
    "edit": ("Check your notes", "Confira as notas"), "fps": ("Timeline fps", "FPS da timeline"),
    "start": ("Timeline starts at", "A timeline começa em"), "save": ("Save markers", "Salvar marcadores"),
    "again": ("Review again", "Revisar de novo"), "remove": ("Remove", "Remover"),
    "none": ("No notes yet.", "Nenhuma nota ainda."),
    "saved": ("Markers saved", "Marcadores salvos"),
    "pending_frames": ("Missing frames: {count}. Click “Save markers” again to retry.",
                       "Imagens pendentes: {count}. Clique em “Salvar marcadores” para tentar de novo."),
    "premiere": ("Premiere: File > Import > markers-premiere.xml. It opens a sequence with your video and the markers.",
                 "Premiere: Arquivo > Importar > markers-premiere.xml. Abre uma sequência com o vídeo e os marcadores."),
    "resolve": ("Resolve: Right-click the timeline in the Media Pool > Timelines > Import > Timeline Markers from EDL.",
                "Resolve: Clique com o botão direito na timeline no Media Pool > Timelines > Import > Timeline Markers from EDL."),
    "agents": ("AI agents: ask yours to read the GRIN notes.", "IAs: peça para a sua ler as notas do GRIN."),
    "folder": ("Folder", "Pasta"),
    "no_whisper": ("Your voice was saved, but the transcriber is not installed. Run pip install faster-whisper to turn "
                   "voice into notes next time.", "Sua voz foi salva, mas o transcritor não está instalado. Rode pip "
                   "install faster-whisper para a voz virar nota na próxima vez."),
    "no_mic": ("The microphone did not open. You can still type notes.", "O microfone não abriu. Você ainda pode digitar notas."),
    "no_video": ("The browser cannot play this video. Export an H.264 mp4.",
                 "O navegador não toca este vídeo. Exporte um mp4 em H.264."),
    "error": ("Something went wrong", "Algo deu errado"), "local": ("Nothing leaves this computer.", "Nada sai deste computador."),
    "keys": ("Space: play or pause. Arrows: 5 seconds. N: type a note.", "Espaço: toca ou pausa. Setas: 5 segundos. N: digitar nota."),
}


def language():
    chosen = store.config()["language"]
    if chosen in LANGUAGES:
        return chosen
    try:
        system = locale.getlocale()[0] or ""
    except ValueError:
        system = ""
    return "pt" if system.lower().startswith(("pt", "portug")) else "en"


def t(key, *values):
    return WORDS[key][LANGUAGES.index(language())].format(*values)


def web():
    i = LANGUAGES.index(language())
    return {k: v[i] for k, v in WEB.items()} | {"lang": ("en", "pt-BR")[i]}
