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
    "setup_tour": ("Take a tour", "Ver o tour"),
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


WORDS.update({
    "pp_invalid": ("Check the review folder, note text and times.", "Confira a pasta da revisão, os textos e os tempos das notas."),
    "pp_no_sequence": ("Open a non-empty sequence in Premiere.", "Abra uma sequência não vazia no Premiere."),
    "pp_confirm": ("Add GRIN markers from the start of this sequence?",
                   "Adicionar marcadores do GRIN a partir do início desta sequência?"),
    "pp_added": ("Added", "Adicionados"),
    "pp_skipped": ("Notes skipped (occupied or outside sequence)", "Notas ignoradas (quadro ocupado ou fora da sequência)"),
    "pp_go": ("Go to the first imported marker?", "Ir ao primeiro marcador importado?"),
    "pp_changed": ("The sequence changed. Run the script again.", "A sequência mudou. Rode o script de novo."),
    "pp_failed": ("Import interrupted. Check markers before retrying.",
                  "Importação interrompida. Confira os marcadores antes de tentar de novo."),
})

# Window: notes across cuts, native exports and the tour.
WORDS.update({
    "c_history": ("pending notes from every cut", "notas pendentes de todos os cortes"),
    "c_export": ("markers for Premiere or Resolve", "marcadores para Premiere ou Resolve"),
    "c_tour": ("show the tour again", "ver o tour de novo"),
    "history_title": ("Pending notes", "Notas pendentes"),
    "history_all": ("All notes", "Todas as notas"),
    "history_empty": ("No pending notes. Nice!", "Nenhuma nota pendente. Boa!"),
    "history_none": ("No saved notes in this project yet.", "Ainda não há notas salvas neste projeto."),
    "history_failed": ("Could not read the notes. Try again.", "Não consegui ler as notas. Tente de novo."),
    "mark_done": ("Done", "Feita"), "reopen": ("Reopen", "Reabrir"),
    "show_done": ("Show done", "Mostrar feitas"), "hide_done": ("Hide done", "Esconder feitas"),
    "note_done": ("Marked as done.", "Marcada como feita."), "note_open": ("Reopened.", "Reaberta."),
    "note_gone": ("Could not change that note. The list was updated.",
                  "Não consegui mudar essa nota. A lista foi atualizada."),
    "back": ("Back", "Voltar"),
    "export_title": ("Export markers", "Exportar marcadores"),
    "export_hint": ("Uses the last saved review of this project. GRIN writes a new script and never opens or changes "
                    "your timeline.",
                    "Usa a última revisão salva deste projeto. O GRIN cria um script novo e nunca abre nem muda a "
                    "sua timeline."),
    "export_premiere": ("Premiere", "Premiere"), "export_resolve": ("Resolve", "Resolve"),
    "exported": ("{0} script saved:", "Script do {0} salvo:"),
    "premiere_how": ("Experimental. Activate a copy of the reviewed sequence, then run this .jsx with JSX Launcher or "
                     "the ExtendScript Debugger. It asks before it adds markers. See docs/PREMIERE.md.",
                     "Experimental. Ative uma cópia da sequência revisada e rode este .jsx com o JSX Launcher ou o "
                     "ExtendScript Debugger. Ele pergunta antes de criar marcadores. Veja docs/PREMIERE.md."),
    "resolve_how": ("Experimental. Open the reviewed timeline. Copy the single line of this .lua file, then in "
                    "Workspace > Console choose Lua, paste and press Enter. It previews first. See docs/RESOLVE.md.",
                    "Experimental. Abra a timeline revisada. Copie a única linha deste .lua e, em Workspace > "
                    "Console, escolha Lua, cole e aperte Enter. Ele mostra uma prévia antes. Veja docs/RESOLVE.md."),
    "export_empty": ("The last review has no notes.", "A última revisão não tem notas."),
    "export_failed": ("Export failed. Check the review folder and try again.",
                      "A exportação falhou. Confira a pasta da revisão e tente de novo."),
    "open_failed": ("Could not open that folder.", "Não consegui abrir essa pasta."),
    "unavailable": ("This part of GRIN is not installed yet.", "Esta parte do GRIN ainda não está instalada."),
    "tour_failed": ("Could not open the tour.", "Não consegui abrir o tour."),
})


def register(strings):
    """Add another module's sentences without replacing existing ones.
    Takes {key: (en, pt)} or {"en": {key: text}, "pt": {key: text}}; a missing pt falls back to en."""
    if strings and set(strings) <= set(LANGUAGES) and all(isinstance(v, dict) for v in strings.values()):
        english = strings.get("en", {})
        keys = set().union(*strings.values())
        strings = {k: tuple(strings.get(lang, {}).get(k, english.get(k, "")) for lang in LANGUAGES) for k in keys}
    for key, pair in strings.items():
        if isinstance(key, str) and isinstance(pair, (tuple, list)) and len(pair) == len(LANGUAGES) \
                and all(isinstance(s, str) for s in pair):
            WORDS.setdefault(key, tuple(pair))


_loaded = set()


def _extra():
    """Onboarding is written separately and imports this module, so its sentences load on first use."""
    import importlib
    for name in ("grin.onboarding",):
        if name in _loaded:
            continue
        try:
            strings = importlib.import_module(name).STRINGS
        except (ImportError, AttributeError):
            continue    # not there yet: try again next time
        if isinstance(strings, dict):
            register(strings)
        _loaded.add(name)


def t(key, *values):
    if key not in WORDS:
        _extra()
    return WORDS[key][LANGUAGES.index(language())].format(*values)


def web():
    i = LANGUAGES.index(language())
    return {k: v[i] for k, v in WEB.items()} | {"lang": ("en", "pt-BR")[i]}


# Generated Resolve Console scripts use the language chosen when exported.
WORDS.update({
    "dr_invalid": ("Invalid review note.", "Nota de revisão inválida."),
    "dr_open": ("Open the reviewed timeline and run this script again.",
                "Abra a timeline revisada e execute este script de novo."),
    "dr_changed": ("Timeline changed or unavailable. Run the preview again.",
                   "A timeline mudou ou está indisponível. Repita a prévia."),
    "dr_preview": ("%d markers ready, %d duplicates, %d conflicts, %d outside the timeline.",
                   "%d marcadores prontos, %d duplicados, %d conflitos, %d fora da timeline."),
    "dr_confirm": ("Check the project, timeline and cut. To add markers, run",
                   "Confira o projeto, a timeline e o corte. Para adicionar marcadores, execute"),
    "dr_seek": ("To visit a marker, replace 1 with its number and run",
                "Para visitar um marcador, troque 1 pelo número dele e execute"),
    "dr_unavailable": ("Cannot navigate to that marker.", "Não foi possível ir até esse marcador."),
    "dr_result": ("%d added, %d failed.", "%d adicionados, %d falharam."),
})

# FFmpeg preflight command
WORDS.update({
    "pf_cli_help": ("Check a local video for black frames, silence and freezes with FFmpeg.",
                    "Verifique quadros pretos, silêncio e congelamentos em um vídeo local com FFmpeg."),
    "pf_cli_video": ("Path to a local video file.", "Caminho de um vídeo local."),
    "pf_cli_json": ("Print a JSON list with times in seconds.", "Exibir uma lista JSON com tempos em segundos."),
    "pf_cli_empty": ("No matching segments detected.", "Nenhum trecho suspeito detectado."),
    "pf_cli_result": ("Segments to review (start and duration)", "Trechos para conferir (início e duração)"),
    "pf_cli_black": ("Black frames", "Quadros pretos"),
    "pf_cli_silence": ("Silence", "Silêncio"),
    "pf_cli_freeze": ("Frozen image", "Imagem congelada"),
})

WORDS.update({
    "pf_input": ("Choose a local MP4, M4V, MOV, MKV or WebM file.", "Escolha um arquivo MP4, M4V, MOV, MKV ou WebM local."),
    "pf_missing": ("Install FFmpeg and add it to PATH.", "Instale o FFmpeg e adicione ao PATH."),
    "pf_limit": ("Too many warnings. Scan a shorter clip.", "Avisos demais. Analise um trecho menor."),
    "pf_timeout": ("Scan exceeded 30 minutes. Try a shorter clip.", "A análise passou de 30 minutos. Tente um trecho menor."),
    "pf_failed": ("FFmpeg could not scan this video.", "O FFmpeg não conseguiu analisar este vídeo."),
})

WORDS.update({
    "c_preflight": ("check a video before delivery", "conferir antes de entregar"),
    "pf_title": ("Preflight", "Checar entrega"),
    "pf_video": ("Video", "Vídeo"),
    "pf_running": ("Scanning locally. You can return later with /preflight.",
                   "Analisando no computador. Volte quando quiser com /preflight."),
    "pf_count": ("{} to review", "{} para conferir"),
})

WORDS.update({
    "shell_home": ("Menu", "Menu"),
    "shell_preferences": ("Settings", "Ajustes"),
    "shell_expand": ("Expand", "Ampliar"),
    "shell_compact": ("Compact", "Reduzir"),
    "shell_size": ("Text size", "Tamanho do texto"),
    "shell_top": ("Keep above other windows", "Sempre em primeiro plano"),
    "shell_still": ("Reduce motion", "Reduzir movimento"),
    "shell_auto": ("Mini while editing (Windows)", "Mini durante a edição (Windows)"),
    "shell_apply": ("Apply", "Aplicar"),
    "shell_save_error": ("Could not save display settings.", "Erro ao salvar ajustes de tela."),
    "shell_hint": ("Tab to select  /  Enter to open", "Tab seleciona  /  Enter abre"),
    "shell_keys": ("Tab selects, Enter opens, Page Up/Down scrolls.", "Tab seleciona, Enter abre, Page Up/Down rola."),
    "shell_resize": ("Drag to resize", "Arraste para redimensionar"),
    "shell_listen": ("Listening", "Ouvindo"),
    "shell_later": ("Waiting", "Aguardando"),
    "shell_work": ("Working", "Trabalhando"),
    "shell_ready": ("Ready", "Pronto"),
    "shell_quiet": ("Quiet", "Silencioso"),
    "shell_check": ("Check", "Verifique"),
    "shell_done": ("Done", "Concluído"),
})

WORDS.update({
    "cep_path": ("Choose a local Adobe CEP folder on Windows or macOS.",
                 "Use uma pasta local do Adobe CEP no Windows ou macOS."),
    "cep_exists": ("The GRIN panel folder already exists. Nothing was replaced.",
                   "A pasta do painel GRIN já existe. Nenhum arquivo foi substituído."),
    "cep_pick": ("Open review.json", "Abrir review.json"),
    "cep_bind": ("Use active sequence", "Usar sequência ativa"),
    "cep_target": ("Destination", "Destino"),
    "cep_source": ("Review", "Revisão"),
    "cep_empty": ("Choose a saved GRIN review.", "Escolha uma revisão salva no GRIN."),
    "cep_invalid": ("Choose a valid review.json up to 16 MiB.", "Escolha um review.json válido de até 16 MiB."),
    "cep_error": ("Check the open sequence and refresh the destination.",
                  "Confira a sequência aberta e atualize o destino."),
    "cep_apply": ("Import markers", "Importar marcadores"),
    "cep_ready": ("Click a note to move the playhead. Times start at the first frame.",
                  "Clique numa nota para mover o cursor. Os tempos começam no primeiro quadro."),
    "cep_progress": ("Preparing markers…", "Preparando marcadores…"),
    "cep_partial": ("Import interrupted. Check the timeline before trying again.",
                    "Importação interrompida. Confira a timeline antes de tentar de novo."),
    "cep_cancel": ("Import cancelled.", "Importação cancelada."),
    "cep_added": ("Markers added", "Marcadores adicionados"),
    "cep_skipped": ("Notes skipped (occupied or out of range)", "Notas ignoradas (quadro ocupado ou fora da sequência)"),
    "cep_confirm": ("Add these markers to the active sequence?", "Adicionar estes marcadores à sequência ativa?"),
})

WORDS.update({
    "home_title": ("What do you want to do?", "O que você quer fazer?"),
    "home_more": ("More actions", "Mais ações"),
    "home_tools": ("Tools and connections", "Ferramentas e conexões"),
    "home_first": ("Pick a task to get started. You can try a video without setting anything up.",
                   "Escolha por onde começar. Dá pra testar com um vídeo sem configurar nada."),
    "home_review": ("START VISION MODE", "LIGAR MODO VISÃO"),
    "home_browser": ("Open in browser", "Abrir no navegador"),
    "home_browser_hint": ("Try the browser if the microphone, screen capture or downloads are unavailable.",
                          "Use o navegador se o microfone, a captura de tela ou os downloads falharem."),
    "home_browser_failed": ("Could not open this review in the browser.", "Não consegui abrir a revisão no navegador."),
    "home_check": ("Check a video before delivery", "Conferir o vídeo antes de entregar"),
    "home_project": ("Open a project", "Abrir um projeto"),
    "home_continue": ("Pick up where I left off", "Continuar de onde parei"),
    "home_watch": ("Watch my exports", "Acompanhar meus renders"),
    "home_panels": ("Editor panels", "Painéis de edição"),
    "home_apps": ("Connect apps", "Conectar apps"),
    "home_help": ("Help", "Ajuda"),
    "home_language": ("Português", "English"),
    "home_ready": ("Skip welcome next time", "Pular as boas-vindas da próxima vez"),
    "home_how": ("Choose a project folder to keep your notes together. Then review a video and save markers.",
                 "Escolha a pasta do projeto para reunir suas notas. Depois revise um vídeo e salve os marcadores."),
    "home_local": ("Reviews stay on this computer. An AI agent you connect can read your notes.",
                   "As revisões ficam neste computador. Uma IA conectada por você pode ler suas notas."),
    "home_keys": ("Click any action or type / for shortcuts. Esc goes back.",
                  "Clique numa ação ou digite / para ver atalhos. Esc volta."),
    "home_loud": ("Resume alerts", "Retomar avisos"),
    "home_quiet": ("Mute alerts", "Silenciar avisos"),
    "home_stopped": ("Where did you stop?", "Onde você parou?"),
    "home_next": ("What comes next?", "Qual é o próximo passo?"),
    "home_decided": ("What did you decide?", "O que você decidiu?"),
    "home_changed": ("Project changed. Open it again to save your note.",
                     "O projeto mudou. Abra de novo para salvar a nota."),
    "home_limit": ("Write 1 to 500 characters.", "Escreva de 1 a 500 caracteres."),
    "home_save_eject": ("Save and eject", "Salvar e ejetar"),
    "home_stable": ("Choose a folder for alerts when a new export stops growing. Check the file before delivery.",
                    "Escolha uma pasta. Aviso quando o arquivo parar de crescer. Confira o vídeo antes de entregar."),
    "home_unwatched": ("Folder alerts are off.", "Avisos da pasta desligados."),
    "home_beta": ("Experimental. Choose an editor to see installation details. Test on a copy of your timeline.",
                  "Experimental. Escolha o editor para ver como instalar. Teste numa cópia da timeline."),
    "home_legacy": ("Older Resolve scripts", "Scripts antigos do Resolve"),
    "home_install_premiere": ("Install the experimental, unsigned GRIN panel in your Adobe CEP extensions folder? "
                              "It may require a CEP development environment. GRIN leaves security settings alone.",
                              "Instalar o painel experimental do GRIN na pasta de extensões do Adobe CEP? "
                              "Ele não tem assinatura e pode exigir um ambiente de desenvolvimento CEP. "
                              "O GRIN mantém as configurações de segurança."),
    "home_install_resolve": ("Install the experimental GRIN panel in your Resolve scripts folder? "
                             "The script will contain a copy of the latest review notes, if available.",
                             "Instalar o painel experimental do GRIN na pasta de scripts do Resolve? "
                             "O script vai incluir uma cópia das notas da última revisão, se houver."),
    "home_copy": ("Copy latest notes for Resolve", "Copiar últimas notas para o Resolve"),
    "home_copied": ("Paste the notes into GRIN Review in Resolve.", "Cole as notas no GRIN Review no Resolve."),
    "home_copy_failed": ("Could not copy the notes.", "Não consegui copiar as notas."),
    "home_install_legacy": ("Copy the older scripts to Resolve? Existing GRIN scripts with the same names will be replaced. "
                            "They require Lua file access and read the last global review.",
                            "Copiar os scripts antigos para o Resolve? Isso substitui os scripts do GRIN com os mesmos nomes. "
                            "Eles exigem acesso a arquivos pelo Lua e leem a última revisão global."),
    "home_installed_premiere": ("Panel copied to {0}. Restart Premiere and check Window > Extensions.",
                                "Painel copiado para {0}. Reinicie o Premiere e confira Janela > Extensões."),
    "home_installed_resolve": ("Panel copied to {0}. Restart Resolve and check Workspace > Scripts.",
                               "Painel copiado para {0}. Reinicie o Resolve e confira Workspace > Scripts."),
    "home_failed": ("Installation failed. {0}", "Não consegui instalar. {0}"),
    "home_typed": ("Voice transcription is unavailable. You can type notes.", "Sem transcrição de voz. Você pode digitar as notas."),
    "review_open": ("Current video", "Vídeo atual"),
    "open_review": ("Resume review", "Retomar revisão"),
    "home_player_failed": ("Could not open the player. Try Resume review.",
                           "Não consegui abrir o player. Clique em Retomar revisão."),
})

WEB.update({
    "speech_mode": ("Transcribe my voice", "Transcrever minha voz"),
    "speech_live": ("Live", "Live"),
    "speech_after": ("After stopping", "Depois"),
    "speech_help": ("Live previews short phrases. Both modes transcribe the full recording after you stop.",
                    "No Live, você vê trechos enquanto fala. Nos dois modos, a transcrição completa vem ao parar."),
    "speech_wait": ("Preparing the live preview. The first use may download the speech model.",
                    "Preparando a prévia. No primeiro uso, o modelo de voz pode ser baixado."),
    "speech_missing": ("Voice recognition is unavailable. Type notes or keep the recording for later.",
                       "Reconhecimento de voz indisponível. Digite notas ou guarde a gravação para depois."),
    "speech_error": ("Live preview unavailable. Keep typing notes. I'll retry the transcription when you stop.",
                     "Prévia indisponível. Continue digitando notas. Vou tentar transcrever ao parar."),
    "speech_preview": ("Preview", "Prévia"),
})

# Built-in review player (grin/player.py).
WORDS.update({
    "player_title": ("GRIN · Review", "GRIN · Modo Visão"),
    "player_opened": ("Review open in the GRIN player", "Revisão aberta no player do GRIN"),
    "player_browser": ("The built-in player is unavailable. The review opened in your browser.",
                       "O player do GRIN não está disponível. A revisão abriu no navegador."),
})

WEB.update({
    "title": ("VISION MODE", "MODO VIS\u00c3O"),
    "record": ("Start with microphone", "Iniciar com microfone"),
    "typed_only": ("Type and draw", "Digitar e desenhar"),
    "intro": ("Review on this computer", "Revis\u00e3o neste computador"),
    "resume": ("Resume at", "Retomar em"),
    "point": ("Point", "Ponto"),
    "region": ("Region", "\u00c1rea"),
    "pen": ("Draw", "Desenhar"),
    "clear": ("Clear", "Limpar"),
    "fullscreen": ("Full screen", "Tela cheia"),
    "capture_browser": ("To record your screen, select Open in browser in GRIN before you start.",
                        "Para gravar a tela, clique em Abrir no navegador no GRIN antes de iniciar."),
    "sound_video": ("Video", "V\u00eddeo"),
    "sound_mic": ("Mic", "Microfone"),
    "add": ("Add", "Anotar"),
    "pin": ("Visual note", "Nota visual"),
    "play_note": ("Replay", "Rever"),
    "draw_hint": ("Mark the picture, then add your note.", "Marque a imagem e adicione a nota."),
    "in_point": ("In", "Entrada"),
    "out_point": ("Out", "Sa\u00edda"),
    "bad_range": ("Set In first, then move forward.", "Marque a entrada e avance o v\u00eddeo."),
    "range_note": ("Selected range", "Trecho marcado"),
    "at_frame": ("At", "Em"),
    "added": ("Note added", "Nota adicionada"),
    "queue": ("Notes in this session", "Notas nesta sess\u00e3o"),
    "position_failed": ("Could not remember the position.", "N\u00e3o consegui salvar a posi\u00e7\u00e3o."),
    "keys": ("Space play/pause   \u2190 \u2192 5s   N note   F full screen   I/O range   Shift+S finish",
             "Espa\u00e7o tocar/pausar   \u2190 \u2192 5s   N nota   F tela cheia   I/O trecho   Shift+S encerrar"),
    "local": ("Voice recording starts only with your permission.", "O microfone s\u00f3 grava com sua permiss\u00e3o."),
})

# DaVinci Resolve review window (grin/panel_resolve.py). "drp_" + name is shown inside Resolve.
WORDS.update({
    "drp_path": ("Use a local DaVinci Resolve user folder. Links and network folders are refused.",
                 "Use uma pasta local de usuário do DaVinci Resolve. Atalhos e pastas de rede são recusados."),
    "drp_missing": ("DaVinci Resolve's user Fusion folder was not found. Open Resolve once, then try again.",
                    "A pasta Fusion do usuário no DaVinci Resolve não foi encontrada. Abra o Resolve uma vez e "
                    "tente de novo."),
    "drp_exists": ("GRIN Review.lua is already in Resolve's Utility scripts. Nothing was replaced. "
                   "To install a new copy, delete that file yourself first.",
                   "O GRIN Review.lua já está nos scripts Utility do Resolve. Nada foi substituído. "
                   "Para instalar uma cópia nova, apague esse arquivo antes."),
    "drp_invalid": ("Check the review notes and their times.", "Confira as notas da revisão e os tempos."),
    "drp_no_review": ("Save a review first.", "Salve uma revisão primeiro."),
    "drp_title": ("GRIN review", "Revisão GRIN"),
    "drp_hint": ("Paste the review text copied from GRIN, or the contents of latest-markers.tsv, then click "
                 "Preview. The text is read as data and never run.",
                 "Cole o texto da revisão copiado do GRIN, ou o conteúdo de latest-markers.tsv, e clique em "
                 "Prévia. O texto é lido como dados e nunca é executado."),
    "drp_load": ("Preview on active timeline", "Prévia na timeline ativa"),
    "drp_review": ("Review: %s, %s", "Revisão: %s, %s"),
    "drp_pasted": ("Review: pasted notes", "Revisão: notas coladas"),
    "drp_target": ("Timeline: %s / %s, starts %s, %s fps", "Timeline: %s / %s, começa em %s, %s fps"),
    "drp_col_tc": ("Timecode", "Timecode"),
    "drp_col_state": ("Status", "Situação"),
    "drp_col_note": ("Note", "Nota"),
    "drp_new": ("new", "nova"),
    "drp_same": ("already there", "já existe"),
    "drp_busy": ("frame taken", "quadro ocupado"),
    "drp_preview": ("%d ready, %d already there, %d frames taken, %d outside the timeline, %d lines ignored.",
                    "%d prontas, %d já existem, %d quadros ocupados, %d fora da timeline, %d linhas ignoradas."),
    "drp_empty": ("No valid notes in the text.", "Nenhuma nota válida no texto."),
    "drp_too_long": ("The text is too long.", "O texto é longo demais."),
    "drp_open": ("Open the reviewed timeline, then click Preview.", "Abra a timeline revisada e clique em Prévia."),
    "drp_changed": ("The timeline or its markers changed. Click Preview again.",
                    "A timeline ou os marcadores mudaram. Clique em Prévia de novo."),
    "drp_stale": ("The text changed. Click Preview again.", "O texto mudou. Clique em Prévia de novo."),
    "drp_pick": ("Preview, then choose a note in the list.", "Faça a prévia e escolha uma nota da lista."),
    "drp_unavailable": ("Cannot move the playhead to that note.", "Não foi possível levar o cursor até essa nota."),
    "drp_jump": ("Go to note", "Ir até a nota"),
    "drp_add": ("Add markers…", "Adicionar marcadores…"),
    "drp_ask": ("Add %d yellow markers to the timeline shown above? Existing markers stay as they are.",
                "Adicionar %d marcadores amarelos à timeline mostrada acima? Os marcadores existentes ficam "
                "como estão."),
    "drp_confirm": ("Yes, add markers", "Sim, adicionar"),
    "drp_cancel": ("Cancel", "Cancelar"),
    "drp_cancelled": ("Nothing was added.", "Nada foi adicionado."),
    "drp_result": ("%d added, %d failed. Check the timeline before saving the project.",
                   "%d adicionados, %d falharam. Confira a timeline antes de salvar o projeto."),
    "drp_close": ("Close", "Fechar"),
    "drp_no_window": ("This Resolve edition does not open script windows. In GRIN, use Export markers > Resolve, "
                      "or import markers-resolve.edl. See docs/RESOLVE.md.",
                      "Esta edição do Resolve não abre janelas de script. No GRIN, use Exportar marcadores > "
                      "Resolve ou importe markers-resolve.edl. Veja docs/RESOLVE.md."),
})

# Review history browser (grin/ui/history_view.py).
WORDS.update({
    "hv_button": ("Browse with stills", "Ver com imagens"),
    "hv_title": ("Review history", "Histórico de revisões"),
    "hv_count": ("{0} of {1} notes", "{0} de {1} notas"),
    "hv_status": ("Show", "Mostrar"),
    "hv_open": ("Open", "Abertas"), "hv_done": ("Done", "Feitas"), "hv_all": ("All", "Todas"),
    "hv_video": ("Video", "Vídeo"),
    "hv_all_videos": ("All videos", "Todos os vídeos"),
    "hv_search": ("Search", "Buscar"),
    "hv_search_hint": ("Search finds words in the note or in the video name.",
                       "A busca acha palavras da nota ou do nome do vídeo."),
    "hv_clear": ("Clear filters", "Limpar filtros"),
    "hv_reload": ("Reload", "Recarregar"),
    "hv_close": ("Close", "Fechar"),
    "hv_loading": ("Loading…", "Carregando…"),
    "hv_no_still": ("No still", "Sem imagem"),
    "hv_state_open": ("Open", "Aberta"), "hv_state_done": ("Done", "Feita"),
    "hv_mark_done": ("Mark as done", "Marcar como feita"),
    "hv_reopen": ("Reopen", "Reabrir"),
    "hv_copy": ("Copy note", "Copiar nota"),
    "hv_copied": ("Note copied.", "Nota copiada."),
    "hv_open_folder": ("Open review folder", "Abrir pasta da revisão"),
    "hv_at": ("{0} in {1}", "{0} em {1}"),
    "hv_saved": ("Review saved {0}", "Revisão salva em {0}"),
    "hv_pick": ("Click a note to read it in full.", "Clique numa nota para ler inteira."),
    "hv_empty_filter": ("No notes match these filters.", "Nenhuma nota com esses filtros."),
    "hv_more": ("Show {0} more", "Mostrar mais {0}"),
    "hv_bulk": ("Mark shown as done ({0})", "Marcar as mostradas como feitas ({0})"),
    "hv_confirm": ("Mark {0} notes as done? You can undo it.", "Marcar {0} notas como feitas? Dá para desfazer."),
    "hv_confirm_yes": ("Yes, mark {0}", "Sim, marcar {0}"),
    "hv_cancel": ("Cancel", "Cancelar"),
    "hv_marked": ("Marked as done: {0}", "Marcada como feita: {0}"),
    "hv_reopened": ("Reopened: {0}", "Reaberta: {0}"),
    "hv_marked_many": ("{0} notes marked as done.", "{0} notas marcadas como feitas."),
    "hv_partial": ("Changed {0} of {1} notes. The list was updated.", "Mudei {0} de {1} notas. A lista foi atualizada."),
    "hv_undo": ("Undo", "Desfazer"),
    "hv_undone": ("Undone.", "Desfeito."),
    "hv_keys": ("Up/Down: choose   Enter: done or reopen   Ctrl+F: search   Ctrl+Z: undo   Right click: more   Esc: close",
                "Cima/Baixo: escolher   Enter: feita ou reabrir   Ctrl+F: buscar   Ctrl+Z: desfazer   "
                "Botão direito: mais   Esc: fechar"),
})

WEB.update({
    "capture_start": ("Record screen",
        "Gravar tela"),
    "capture_again": ("Record again",
        "Gravar de novo"),
    "capture_privacy": ("Privacy: the recording shows everything in the window or screen you pick, including notifications and private data. It stays in this browser until you save it. Nothing leaves this computer.",
        "Privacidade: a gravacao mostra tudo na janela ou tela que voce escolher, inclusive notificacoes e dados pessoais. Ela fica so neste navegador ate voce salvar. Nada sai deste computador."),
    "capture_mic": ("Your microphone is not recorded here. The GRIN player handles it.",
        "O microfone nao entra aqui. O player do GRIN cuida dele."),
    "capture_system_audio": ("Include system audio (if the browser offers it)",
        "Incluir o som do sistema (se o navegador oferecer)"),
    "capture_camera_on": ("Turn on camera",
        "Ligar camera"),
    "capture_camera_off": ("Turn off camera",
        "Desligar camera"),
    "capture_camera_note": ("The camera goes in a corner of the recording. Turn it on before you start.",
        "A camera aparece num canto da gravacao. Ligue antes de comecar."),
    "capture_go": ("Choose what to share",
        "Escolher o que compartilhar"),
    "capture_cancel": ("Cancel",
        "Cancelar"),
    "capture_waiting": ("Waiting for the browser...",
        "Esperando o navegador..."),
    "capture_rec": ("REC",
        "GRAVANDO"),
    "capture_screen": ("screen",
        "tela"),
    "capture_with_audio": ("system audio",
        "som do sistema"),
    "capture_with_camera": ("camera",
        "camera"),
    "capture_stop": ("Stop and save",
        "Parar e salvar"),
    "capture_stopping": ("Finishing the file...",
        "Fechando o arquivo..."),
    "capture_save": ("Save WebM",
        "Salvar WebM"),
    "capture_save_other": ("Save video",
        "Salvar video"),
    "capture_discard": ("Discard",
        "Descartar"),
    "capture_saved_hint": ("The browser saves the file where you choose. Nothing was uploaded.",
        "O navegador salva o arquivo onde voce escolher. Nada foi enviado."),
    "capture_unsaved": ("Not saved yet.",
        "Ainda nao foi salvo."),
    "capture_sure_discard": ("Discard this recording without saving?",
        "Descartar esta gravacao sem salvar?"),
    "capture_unsupported": ("This browser cannot record the screen from this page.",
        "Este navegador nao grava a tela por esta pagina."),
    "capture_cancelled": ("Screen sharing was cancelled. Nothing was recorded.",
        "O compartilhamento foi cancelado. Nada foi gravado."),
    "capture_blocked": ("Screen sharing was blocked. Nothing was recorded.",
        "O compartilhamento foi bloqueado. Nada foi gravado."),
    "capture_no_audio": ("No system audio was shared. Recording the picture only.",
        "Nenhum som do sistema foi compartilhado. Gravando so a imagem."),
    "capture_no_camera": ("Camera unavailable or blocked. Recording without it.",
        "Camera indisponivel ou bloqueada. Grava sem ela."),
    "capture_failed": ("Recording failed",
        "A gravacao falhou"),
    "capture_empty": ("Nothing was recorded.",
        "Nada foi gravado."),
    "capture_other_format": ("This browser cannot make WebM. The file uses its own format.",
        "Este navegador nao gera WebM. O arquivo sai no formato dele."),
})
