"""A short tour of GRIN: what the frog shows, a pretend timed review and a few tips.

The tour reads no project, review, progress or question, and it writes nothing.
Register the words, then open it from the window:

    i18n.WORDS.update(onboarding.STRINGS)
    onboarding.show(parent)

Tkinter, the theme and i18n are imported inside show(), so importing this module needs no screen.
"""

STEP_MS = 1000      # one pretend second per tick. Nothing in the tour changes faster than 0.8 s.
LENGTH = 24         # seconds in the pretend clip
SAMPLE = ((4, "tour_note_music"), (11, "tour_note_pause"), (19, "tour_note_warm"))
PAGES = ("welcome", "project", "review", "agent", "tips")
TIPS = ("tour_tip_slash", "tour_tip_keys", "tour_tip_eject", "tour_tip_apps", "tour_tip_language", "tour_tip_local")
WIDTH = 460

# Every key starts with "tour_" so it cannot overwrite a word already in i18n.WORDS.
STRINGS = {
    "tour_title": ("GRIN tour", "Tour do GRIN"),
    "tour_step": ("Step {0} of {1}", "Passo {0} de {1}"),
    "tour_back": ("Back", "Voltar"),
    "tour_next": ("Next", "Avançar"),
    "tour_done": ("Done", "Concluir"),
    "tour_hint": ("Esc closes the tour. Nothing here is saved.", "Esc fecha o tour. Nada aqui é salvo."),
    "tour_welcome_h": ("Hi, I am GRIN.", "Oi, eu sou o GRIN."),
    "tour_welcome_b": ("I am the frog in the corner of your screen. I show your exports, your review notes "
                       "and questions from your AI, without filling your chat.",
                       "Sou o sapo no canto da tela. Mostro seus exports, suas notas de revisão "
                       "e as perguntas da sua IA, sem encher o seu chat."),
    "tour_project_h": ("I remember where you stopped", "Eu lembro onde você parou"),
    "tour_project_b": ("Load a project folder with /load. Then write /stopped, /next and /decided. "
                       "Tomorrow you see where you stopped, what comes next and what you decided.",
                       "Carregue a pasta do projeto com /load. Depois escreva /stopped, /next e /decided. "
                       "Amanhã você vê onde parou, o que vem depois e o que decidiu."),
    "tour_review_h": ("Review while you watch", "Revise enquanto assiste"),
    "tour_review_b": ("Press Play. In this pretend review, each note lands at the second you say or type it. "
                      "Your notes can become markers on the timeline.",
                      "Aperte Tocar. Nesta revisão de mentira, cada nota cai no segundo em que você fala ou digita. "
                      "Suas notas podem virar marcadores na timeline."),
    "tour_sample": ("Sample clip. Nothing is recorded.", "Clipe de exemplo. Nada é gravado."),
    "tour_play": ("Play", "Tocar"),
    "tour_pause": ("Pause", "Pausar"),
    "tour_again": ("Play again", "Tocar de novo"),
    "tour_note_music": ("Lower the music", "Baixar a música"),
    "tour_note_pause": ("Trim this pause", "Cortar esta pausa"),
    "tour_note_warm": ("Color too warm here", "Cor quente demais aqui"),
    "tour_agent_h": ("Your AI reports here", "Sua IA avisa aqui"),
    "tour_agent_b": ("Long tasks show a bar with the current step. When your AI needs you, "
                     "it asks one short question here. No answer is not a yes.",
                     "Tarefas longas mostram uma barra com a etapa atual. Quando a sua IA precisa de você, "
                     "ela faz uma pergunta curta aqui. Sem resposta não é sim."),
    "tour_sample_task": ("Captions", "Legendas"),
    "tour_sample_step": ("line 17 of 42", "linha 17 de 42"),
    "tour_sample_ask": ("Burn the captions in?", "Gravar as legendas no vídeo?"),
    "tour_sample_options": ("yes    no    later", "sim    não    depois"),
    "tour_tips_h": ("Tips", "Dicas"),
    "tour_tips_b": ("A few things worth knowing on day one.", "Algumas coisas boas de saber no primeiro dia."),
    "tour_tip_slash": ("Type / to see every command.", "Digite / para ver todos os comandos."),
    "tour_tip_keys": ("In a review, Space plays or pauses, the arrows jump 5 seconds and N types a note.",
                      "Na revisão, Espaço toca ou pausa, as setas pulam 5 segundos e N digita uma nota."),
    "tour_tip_eject": ("/eject closes the project and asks where you stopped.",
                       "/eject fecha o projeto e pergunta onde você parou."),
    "tour_tip_apps": ("/apps lets you choose which app features to turn on.",
                      "/apps deixa você escolher quais recursos de apps ativar."),
    "tour_tip_language": ("/language switches between English and Portuguese.",
                          "/language troca entre inglês e português."),
    "tour_tip_local": ("Nothing leaves this computer.", "Nada sai deste computador."),
}


def clock(seconds):
    return f"{seconds // 60}:{seconds % 60:02d}"


def heard(second):
    """Keys of the pretend notes already said at this second of the clip, in order."""
    return [key for at, key in SAMPLE if at <= second]


def show(parent):
    """Open the tour over parent and return it. The caller must have registered STRINGS."""
    import tkinter as tk
    from .i18n import t
    from .ui import theme
    return Tour(parent, tk, t, theme)


class Tour:
    def __init__(self, parent, tk, t, theme):
        from tkinter import font
        self.tk, self.t, self.th = tk, t, theme
        self.page, self.second, self.playing, self.timer = 0, 0, False, None
        top = self.top = tk.Toplevel(parent, bg=theme.BG, padx=18, pady=14)
        top.resizable(False, False)
        top.attributes("-topmost", True)      # the GRIN window is topmost too
        top.protocol("WM_DELETE_WINDOW", self.close)
        top.bind("<Destroy>", self.forget)
        top.bind("<Escape>", lambda e: self.close())
        top.bind("<Right>", lambda e: self.go(self.page + 1) if self.page < len(PAGES) - 1 else None)
        top.bind("<Left>", lambda e: self.back())
        top.bind("<space>", self.space)
        base = font.nametofont("TkDefaultFont", root=top)
        self.font = base.copy()
        self.bold = base.copy()
        size = base.cget("size")             # negative sizes are pixels in Tk
        self.bold.configure(weight="bold", size=size + 3 if size > 0 else size - 4)
        label = dict(bg=theme.BG, anchor="w", justify="left", wraplength=WIDTH, font=self.font)
        self.counter = tk.Label(top, fg=theme.SOFT, **label)
        self.heading = tk.Label(top, fg=theme.TEXT, **(label | {"font": self.bold}))
        self.body = tk.Label(top, fg=theme.TEXT, **label)
        self.stage = tk.Frame(top, bg=theme.BG)
        foot = tk.Frame(top, bg=theme.BG)
        self.hint = tk.Label(foot, fg=theme.SOFT, **(label | {"wraplength": WIDTH - 160}))
        button = dict(bg=theme.FIELD, fg=theme.TEXT, activebackground=theme.ACTIVE, activeforeground=theme.TEXT,
                      relief="flat", bd=0, padx=12, pady=4, font=self.font, cursor="hand2")
        self.forward = tk.Button(foot, command=self.next, **button)
        self.backward = tk.Button(foot, command=self.back, **button)
        for w in (self.counter, self.heading, self.body):
            w.pack(fill="x", pady=(0, 6))
        self.stage.pack(fill="x", pady=(4, 10))
        foot.pack(fill="x")
        self.hint.pack(side="left")
        self.forward.pack(side="right")
        self.backward.pack(side="right", padx=(0, 6))
        self.go(0)
        top.focus_set()

    # Pages

    def go(self, page):
        self.stop()
        self.page, self.second = page, 0
        t, name = self.t, PAGES[page]
        self.top.title(t("tour_title"))
        self.counter.config(text=t("tour_step", page + 1, len(PAGES)))
        self.heading.config(text=t(f"tour_{name}_h"))
        self.body.config(text=t(f"tour_{name}_b"))
        self.hint.config(text=t("tour_hint"))
        self.forward.config(text=t("tour_done" if page == len(PAGES) - 1 else "tour_next"))
        self.backward.config(text=t("tour_back"), state="disabled" if page == 0 else "normal")
        for child in self.stage.winfo_children():
            child.destroy()
        self.canvas = self.play_button = None
        getattr(self, "stage_" + name, lambda: None)()

    def next(self):
        if self.page == len(PAGES) - 1:
            self.close()
        else:
            self.go(self.page + 1)

    def back(self):
        if self.page > 0:
            self.go(self.page - 1)

    def close(self):
        self.stop()
        if self.top.winfo_exists():
            self.top.destroy()

    def forget(self, event):
        if str(event.widget) == str(self.top):     # children send <Destroy> here too
            self.stop()

    def space(self, event):
        # A focused button already reacts to Space. Playing here too would undo its press.
        if PAGES[self.page] == "review" and not isinstance(event.widget, self.tk.Button):
            self.play()

    # The pretend review

    def stage_review(self):
        tk, th = self.tk, self.th
        self.canvas = tk.Canvas(self.stage, bg=th.BG, highlightthickness=0, bd=0, width=WIDTH, height=150)
        self.canvas.pack(fill="x")
        self.play_button = tk.Button(self.stage, command=self.play, bg=th.ACTIVE, fg=th.TEXT,
                                     activebackground=th.HOVER, activeforeground=th.TEXT, relief="flat", bd=0,
                                     padx=12, pady=4, font=self.font, cursor="hand2")
        self.play_button.pack(anchor="w", pady=(6, 0))
        self.draw_review()

    def x(self, second):
        return 8 + (WIDTH - 16) * second / LENGTH

    def draw_review(self):
        c, th, t = self.canvas, self.th, self.t
        if c is None:
            return
        c.delete("all")
        c.create_text(8, 10, text=t("tour_sample"), fill=th.SOFT, font=self.font, anchor="w")
        c.create_rectangle(self.x(0), 34, self.x(LENGTH), 40, fill=th.LINE, width=0)
        c.create_rectangle(self.x(0), 34, self.x(self.second), 40, fill=th.GREEN, width=0)
        for at, _ in SAMPLE:
            if at <= self.second:
                c.create_line(self.x(at), 26, self.x(at), 48, fill=th.AMBER, width=2)
        c.create_text(self.x(LENGTH), 10, text=f"{clock(self.second)} / {clock(LENGTH)}",
                      fill=th.TEXT, font=self.font, anchor="e")
        y = 66
        for at, key in SAMPLE:
            if at <= self.second:
                c.create_text(8, y, text=clock(at), fill=th.AMBER, font=self.font, anchor="w")
                c.create_text(60, y, text=t(key), fill=th.TEXT, font=self.font, anchor="w", tags="note")
                y += 24
        label = "tour_pause" if self.playing else "tour_again" if self.second >= LENGTH else "tour_play"
        self.play_button.config(text=t(label))

    def notes(self):
        """The note sentences on screen now."""
        if self.canvas is None:
            return []
        return [self.canvas.itemcget(i, "text") for i in self.canvas.find_withtag("note")]

    def play(self):
        if self.canvas is None:
            return
        if self.playing:
            self.stop()
        else:
            if self.second >= LENGTH:
                self.second = 0
            self.playing = True
            self.timer = self.top.after(STEP_MS, self.tick)
        self.draw_review()

    def tick(self):
        self.cancel()          # a tick called by hand must not leave the scheduled one behind
        if not self.playing or self.canvas is None:
            return
        self.second = min(self.second + 1, LENGTH)
        if self.second >= LENGTH:
            self.playing = False
        else:
            self.timer = self.top.after(STEP_MS, self.tick)
        self.draw_review()

    def stop(self):
        self.playing = False
        self.cancel()

    def cancel(self):
        if self.timer is not None:
            try:
                self.top.after_cancel(self.timer)
            except self.tk.TclError:
                pass
            self.timer = None

    # The other pages

    def stage_agent(self):
        th, t = self.th, self.t
        c = self.tk.Canvas(self.stage, bg=th.BG, highlightthickness=0, bd=0, width=WIDTH, height=96)
        c.pack(fill="x")
        c.create_text(8, 10, text=t("tour_sample_task"), fill=th.TEXT, font=self.bold, anchor="w")
        c.create_text(WIDTH - 8, 10, text="40%", fill=th.SOFT, font=self.font, anchor="e")
        c.create_rectangle(8, 26, WIDTH - 8, 32, fill=th.LINE, width=0)
        c.create_rectangle(8, 26, 8 + (WIDTH - 16) * 0.4, 32, fill=th.GREEN, width=0)
        c.create_text(8, 46, text=t("tour_sample_step"), fill=th.SOFT, font=self.font, anchor="w")
        c.create_text(8, 74, text=t("tour_sample_ask"), fill=th.AMBER, font=self.font, anchor="w")
        c.create_text(WIDTH - 8, 74, text=t("tour_sample_options"), fill=th.TEXT, font=self.font, anchor="e")

    def stage_tips(self):
        th = self.th
        for key in TIPS:
            self.tk.Label(self.stage, text="•  " + self.t(key), bg=th.BG, fg=th.TEXT, font=self.font, anchor="w",
                          justify="left", wraplength=WIDTH).pack(fill="x", pady=1)
