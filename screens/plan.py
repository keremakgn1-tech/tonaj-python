"""
TONAJ - Program sekmesi (program profili).

Aktif programin profili (ad, hedef, bolunme, haftalik gun), programin NASIL
ilerledigi (kurallar), gunler ve hareketler. Birden fazla program
(Programlar penceresi) ve sablondan program olusturma sihirbazi.

Antrenmani baslatma, hedef penceresi, hareket secici gibi islemler Bugun
ekraninin (ProgramScreen, ekran adi "program") yontemleri uzerinden yapilir;
boylece antrenman akisi tek yerde kalir.
"""
from kivy.app import App
from kivy.uix.screenmanager import Screen
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.button import Button
from kivy.uix.popup import Popup
from kivy.uix.widget import Widget
from kivy.graphics import Color, Rectangle
from kivy.metrics import dp
from kivy.clock import Clock

import core
from shared import (
    CARD, RAISED, TEXT, MUTED, FAINT, ACCENT, ACCENT_DARK, ACCENT_SOFT, DANGER, SELECTED,
    TRANSPARENT, ICON_BTN_SIZE, Card, label, mono_label, styled_button, heading, chip, LineIcon,
    ClickableRow, confirm_dialog, toast, fit_popup_to_content, target_label, parse_day_name,
    exercise_search_input, sp_, bg_rect, _find_scrollview, make_stepper,
    round_display_weight, to_display_weight, to_storage_kg, weight_unit,
)


def caption(text, height=None):
    if height is None:
        return label(text, size=12, bold=True, color=FAINT, height=dp(22))
    from kivy.uix.label import Label
    lb = Label(text=text, font_name="Roboto", bold=True, font_size=sp_(12), color=FAINT,
               halign="left", valign="middle", size_hint_y=None, height=height)
    lb.bind(size=lambda *_: setattr(lb, "text_size", lb.size))
    lb.text_size = lb.size
    return lb


def program_subtitle(prog):
    goal = core.GOALS.get(prog.get("goal"), core.GOALS[core.DEFAULT_GOAL])["label"]
    split = core.SPLITS.get(prog.get("split"), core.SPLITS["custom"])["label"]
    return f"{goal} · {split} · haftada {prog.get('daysPerWeek') or len(prog.get('days', []))} gün"


class PlanScreen(Screen):
    def __init__(self, **kw):
        super().__init__(**kw)
        self.edit_mode = False

    def on_pre_enter(self):
        self.render()

    def ps(self):
        return self.manager.get_screen("program")

    def render(self, keep_scroll=False):
        app = App.get_running_app()
        prev = _find_scrollview(self)
        prev_y = prev.scroll_y if (keep_scroll and prev is not None) else None
        self.clear_widgets()
        self.add_widget(self.render_planner(app.state))
        if prev_y is not None:
            sv = _find_scrollview(self)
            if sv is not None:
                Clock.schedule_once(lambda *_: setattr(sv, "scroll_y", prev_y), 0)

    # ------------------------------------------------------------------
    # Ana gorunum
    # ------------------------------------------------------------------
    def render_planner(self, state):
        app = App.get_running_app()
        ps = self.ps()
        prog = state["program"]
        scroll = ScrollView()
        col = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(12),
                        padding=[dp(16), dp(16), dp(16), dp(24)])
        col.bind(minimum_height=col.setter("height"))

        top = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
        top.add_widget(heading("Program", size=30, height=dp(44)))
        progs_btn = styled_button("Programlar", color=RAISED, text_color=TEXT,
                                  size_hint=(None, None), size=(dp(118), dp(40)), font_size=sp_(14))
        progs_btn.bind(on_release=lambda *_: self.open_programs())
        top.add_widget(progs_btn)
        col.add_widget(top)

        # ---- Profil karti + kurallar ----
        card = Card(size_hint_y=None)
        card.spacing = dp(4)
        card.bind(minimum_height=card.setter("height"))
        head = BoxLayout(size_hint_y=None, height=dp(34), spacing=dp(8))
        head.add_widget(heading(prog.get("name") or "Programım", size=24, height=dp(34)))
        wrap = BoxLayout(size_hint=(None, None), size=(dp(64), dp(34)), padding=(0, dp(4)))
        wrap.add_widget(chip("Aktif", width=dp(64)))
        head.add_widget(wrap)
        card.add_widget(head)
        card.add_widget(label(program_subtitle(prog), size=13.5, color=MUTED, height=dp(20)))
        card.add_widget(Widget(size_hint_y=None, height=dp(6)))
        card.add_widget(caption("NASIL İLERLER?"))
        icons = {"Ağırlık artışı": "arrow_up", "Duraklama": "minus", "Deload": "wave"}
        for title, text in core.rules_summary(state):
            card.add_widget(self._rule_row(icons.get(title, "trend"), title, text))
        edit_rules = styled_button("Kuralları düzenle", color=RAISED, text_color=TEXT, height=dp(44))
        edit_rules.bind(on_release=lambda *_: self.open_rules_editor())
        card.add_widget(Widget(size_hint_y=None, height=dp(4)))
        card.add_widget(edit_rules)
        self._profile_card = card
        col.add_widget(card)

        advice = core.deload_advice(state)
        if advice["recommend"]:
            col.add_widget(ps._build_deload_strip(advice))

        # ---- Gunler ----
        days_head = BoxLayout(size_hint_y=None, height=dp(36))
        days_head.add_widget(caption("GÜNLER", height=dp(36)))
        edit_btn = styled_button("Bitti" if self.edit_mode else "Düzenle",
                                 color=SELECTED if self.edit_mode else RAISED, text_color=TEXT,
                                 size_hint=(None, None), size=(dp(96), dp(34)), font_size=sp_(13.5))

        def toggle_edit(*_):
            self.edit_mode = not self.edit_mode
            self.render(keep_scroll=True)
        edit_btn.bind(on_release=toggle_edit)
        days_head.add_widget(edit_btn)
        col.add_widget(days_head)

        if not prog["days"]:
            empty = Card(size_hint_y=None)
            empty.bind(minimum_height=empty.setter("height"))
            empty.add_widget(label("Bu programda henüz gün yok.", size=15, color=TEXT))
            empty.add_widget(label("Hazır bir şablonla başlayabilir ya da Düzenle'den günleri kendin "
                                   "ekleyebilirsin.", size=13, color=MUTED))
            wiz = styled_button("Şablondan program oluştur", height=dp(46))
            wiz.bind(on_release=lambda *_: self.open_wizard())
            empty.add_widget(wiz)
            col.add_widget(empty)

        next_id = core.next_suggested_day_id(state)
        for day in prog["days"]:
            col.add_widget(self.day_card(state, day, is_next=(day["id"] == next_id), editable=self.edit_mode))

        if self.edit_mode:
            add_btn = styled_button("+ Gün ekle", color=RAISED, text_color=TEXT)
            add_btn.bind(on_release=lambda *_: (core.add_program_day(state), app.save(), self.render(keep_scroll=True)))
            col.add_widget(add_btn)

        free_btn = styled_button("Serbest antrenman", color=RAISED, text_color=TEXT)
        free_btn.bind(on_release=lambda *_: ps.start_session(None))
        col.add_widget(free_btn)

        scroll.add_widget(col)
        return scroll

    def _rule_row(self, icon_kind, title, text):
        row = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(12), padding=(0, dp(6)))
        icol = BoxLayout(orientation="vertical", size_hint_x=None, width=dp(34))
        ico = BoxLayout(size_hint=(None, None), size=(dp(34), dp(34)), padding=dp(8))
        bg_rect(ico, ACCENT_SOFT, radius=dp(10))
        ico.add_widget(LineIcon(kind=icon_kind, color=list(ACCENT)))
        icol.add_widget(Widget())
        icol.add_widget(ico)
        txt = BoxLayout(orientation="vertical", spacing=dp(1), size_hint_y=None)
        txt.bind(minimum_height=txt.setter("height"))
        t1 = label(title, size=14.5, bold=True, color=TEXT)
        t2 = label(text, size=13, color=MUTED)
        txt.add_widget(t1)
        txt.add_widget(t2)
        row.add_widget(icol)
        row.add_widget(txt)
        # Yukseklik metne gore: aciklama kac satira sariliyorsa o kadar.
        txt.bind(height=lambda *_: setattr(row, "height", max(dp(46), txt.height + dp(12))))
        # Ikon, metin blogunun ust hizasinda dursun
        txt.bind(height=lambda *_: setattr(icol, "padding", (0, 0, 0, max(0, txt.height - dp(34)))))
        return row

    def day_card(self, state, day, is_next, editable):
        app = App.get_running_app()
        ps = self.ps()
        card = Card(size_hint_y=None)
        card.spacing = dp(4)
        card.bind(minimum_height=card.setter("height"))
        if is_next:
            with card.canvas.after:
                Color(*ACCENT)
                stripe = Rectangle(pos=card.pos, size=(dp(3), card.height))

            def _upd(*_):
                stripe.pos = (card.x, card.y + dp(18))
                stripe.size = (dp(3), max(0, card.height - dp(36)))
            card.bind(pos=_upd, size=_upd)

        _ordinal, headline, meta = parse_day_name(day["name"])
        head = BoxLayout(size_hint_y=None, height=dp(30), spacing=dp(8))
        head.add_widget(label(headline, size=17, bold=True, color=TEXT, height=dp(30)))
        if is_next:
            wrap = BoxLayout(size_hint=(None, None), size=(dp(72), dp(30)), padding=(0, dp(2)))
            wrap.add_widget(chip("Sırada", width=dp(72)))
            head.add_widget(wrap)
        card.add_widget(head)
        names = [e["name"] for e in day["exercises"]]
        preview = ", ".join(names[:3]) + ("…" if len(names) > 3 else "")
        sub = f"{len(names)} hareket" + (f" · {preview}" if preview else "") + (f" · {meta}" if meta else "")
        sub_lbl = label(sub, size=13, color=MUTED, height=dp(18))
        sub_lbl.shorten = True
        sub_lbl.shorten_from = "right"
        card.add_widget(sub_lbl)

        if editable:
            tools = BoxLayout(size_hint_y=None, height=ICON_BTN_SIZE, spacing=dp(4))
            up = Button(text="↑", size_hint=(None, None), size=(ICON_BTN_SIZE, ICON_BTN_SIZE), background_color=TRANSPARENT, color=FAINT)
            down = Button(text="↓", size_hint=(None, None), size=(ICON_BTN_SIZE, ICON_BTN_SIZE), background_color=TRANSPARENT, color=FAINT)
            dup = Button(text="Kopya", size_hint=(None, None), size=(dp(60), ICON_BTN_SIZE), background_color=TRANSPARENT, color=MUTED, font_size=sp_(13))
            delete = Button(text="Günü sil", size_hint=(None, None), size=(dp(76), ICON_BTN_SIZE), background_color=TRANSPARENT, color=DANGER, font_size=sp_(13))
            up.bind(on_release=lambda *_: (core.move_program_day(state, day["id"], -1), app.save(), self.render(keep_scroll=True)))
            down.bind(on_release=lambda *_: (core.move_program_day(state, day["id"], 1), app.save(), self.render(keep_scroll=True)))
            dup.bind(on_release=lambda *_: (core.duplicate_program_day(state, day["id"]), app.save(), self.render(keep_scroll=True)))
            delete.bind(on_release=lambda *_: ps.confirm_delete_day(day["id"]))
            for w in (up, down, dup, BoxLayout(), delete):
                tools.add_widget(w)
            card.add_widget(tools)

        # Hareket listesi: gorunum modunda da gorunur (hedefleriyle); duzenleme
        # modunda dokununca hedef penceresi + sira/cikar dugmeleri.
        if day["exercises"]:
            card.add_widget(Widget(size_hint_y=None, height=dp(4)))
        elif editable:
            card.add_widget(label("Bu günde hareket yok. Aşağıdan ekle.", size=13, color=FAINT, height=dp(24)))
        for i, ex in enumerate(day["exercises"]):
            row = ClickableRow(size_hint_y=None, height=dp(36), spacing=dp(4),
                               padding=(0, 0 if editable else dp(8)))
            row.add_widget(label(ex["name"], size=14.5, color=TEXT))
            tgt = target_label(ex) or ("hedef yok" if editable else "")
            row.add_widget(mono_label(tgt, size=13, color=MUTED, halign="right",
                                      size_hint_x=None, width=dp(128) if editable else dp(150)))
            if editable:
                row.bind(on_release=lambda *_, d=day, e=ex: ps.open_target_editor(d, e["name"]))
                up = Button(text="↑", size_hint=(None, None), size=(ICON_BTN_SIZE, ICON_BTN_SIZE), background_color=TRANSPARENT, color=FAINT, font_size=sp_(15))
                down = Button(text="↓", size_hint=(None, None), size=(ICON_BTN_SIZE, ICON_BTN_SIZE), background_color=TRANSPARENT, color=FAINT, font_size=sp_(15))
                up.bind(on_release=lambda *_, d=day, idx=i: (core.move_day_exercise(state, d["id"], idx, -1), app.save(), self.render(keep_scroll=True)))
                down.bind(on_release=lambda *_, d=day, idx=i: (core.move_day_exercise(state, d["id"], idx, 1), app.save(), self.render(keep_scroll=True)))
                rm = Button(text="×", size_hint=(None, None), size=(ICON_BTN_SIZE, ICON_BTN_SIZE), background_color=TRANSPARENT, color=MUTED, font_size=sp_(17))
                rm.bind(on_release=lambda *_, d=day, idx=i: (core.remove_exercise_from_day(state, d["id"], idx), app.save(), self.render(keep_scroll=True)))
                for w in (up, down, rm):
                    row.add_widget(w)
            card.add_widget(row)

        actions = BoxLayout(size_hint_y=None, height=dp(56), spacing=dp(12), padding=(0, dp(10), 0, 0))
        if editable:
            add_ex = Button(text="+ Hareket", background_color=TRANSPARENT, color=TEXT, font_size=sp_(14),
                            size_hint_x=None, width=dp(96))
            add_ex.bind(on_release=lambda *_: ps.open_exercise_picker(day["id"]))
            actions.add_widget(add_ex)
        deload = Button(text="Deload", background_color=TRANSPARENT, color=MUTED, font_size=sp_(14),
                        size_hint_x=None, width=dp(70))
        deload.bind(on_release=lambda *_: confirm_dialog(
            "Deload Antrenmanı",
            "Hafif (deload) antrenman başlatılsın mı? Set sayıları yaklaşık %60'a düşer, ağırlık önerisi yapılmaz.",
            lambda: ps.start_session(day["id"], is_deload=True), confirm_text="Başlat"))
        actions.add_widget(deload)
        actions.add_widget(BoxLayout())
        start = styled_button("Başla", color=ACCENT if is_next else RAISED,
                              text_color=ACCENT_DARK if is_next else TEXT,
                              size_hint_x=None, width=dp(132), height=dp(46))
        start.bind(on_release=lambda *_: ps.start_session(day["id"]))
        actions.add_widget(start)
        card.add_widget(actions)
        return card

    # ------------------------------------------------------------------
    # Kurallari duzenle
    # ------------------------------------------------------------------
    def _choices(self, options, current, on_pick, height=dp(40)):
        row = BoxLayout(size_hint_y=None, height=height, spacing=dp(6))
        btns = {}

        def paint(sel):
            for v, b in btns.items():
                b.background_color = SELECTED if v == sel else RAISED
                b.outline = v != sel
                b.color = TEXT if v == sel else MUTED

        for value, text in options:
            b = styled_button(text, color=RAISED, text_color=MUTED, height=height, font_size=sp_(14))
            b.bind(on_release=lambda *_a, v=value: (on_pick(v), paint(v)))
            btns[value] = b
            row.add_widget(b)
        paint(current)
        return row

    def open_rules_editor(self):
        app = App.get_running_app()
        state = app.state
        prog = state["program"]
        rules = core.program_rules(state)
        sel = {"goal": core.program_goal(state), "days": int(prog.get("daysPerWeek") or 3),
               "ps": rules["progressionSessions"], "dw": rules["deloadWeeks"]}
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(14), size_hint_y=None)
        content.bind(minimum_height=content.setter("height"))
        inner = BoxLayout(orientation="vertical", spacing=dp(8), size_hint_y=None)
        inner.bind(minimum_height=inner.setter("height"))
        body = ScrollView(size_hint_y=None, do_scroll_x=False, bar_width=dp(3))
        body.add_widget(inner)
        content.add_widget(body)

        def setter(key):
            return lambda v: sel.__setitem__(key, v)

        inner.add_widget(label("Hedef", size=14, bold=True, height=dp(20)))
        inner.add_widget(self._choices([(g, core.GOALS[g]["label"]) for g in core.GOAL_ORDER], sel["goal"], setter("goal")))
        inner.add_widget(label("Hedefi girilmemiş hareketlerin tekrar aralığını ve önerilen dinlenmeyi belirler.",
                               size=12, color=FAINT))
        inner.add_widget(label("Haftada kaç gün", size=14, bold=True, height=dp(20)))
        inner.add_widget(self._choices([(n, str(n)) for n in range(2, 7)], sel["days"], setter("days")))
        inner.add_widget(label("Artış için gereken antrenman", size=14, bold=True, height=dp(20)))
        inner.add_widget(self._choices([(1, "1 antrenman"), (2, "2 antrenman")], sel["ps"], setter("ps")))
        inner.add_widget(label("Tüm setlerde tavan tekrara üst üste kaç antrenman ulaşınca ağırlık artsın. "
                               "2 daha kontrollüdür.", size=12, color=FAINT))
        unit = weight_unit()
        init_disp = round_display_weight(to_display_weight(rules["defaultIncrementKg"]))
        mn, mx, st_ = (0.5, 110.0, 0.5) if unit == "lb" else (core.MIN_INCREMENT_STEP_KG, core.MAX_INCREMENT_STEP_KG, 0.25)
        step_in = make_stepper(f"Varsayılan artış adımı ({unit})", init_disp, step=st_, decimals=True,
                               min_val=mn, max_val=mx)
        inner.add_widget(step_in)
        inner.add_widget(label("Makinesi farklı artan hareketlere hareketin Hedef penceresinden ya da "
                               "Gelişim'den ayrı adım verebilirsin.", size=12, color=FAINT))
        inner.add_widget(label("Deload sıklığı", size=14, bold=True, height=dp(20)))
        inner.add_widget(self._choices([(w, f"{w} hafta") for w in core.DELOAD_WEEK_CHOICES], sel["dw"], setter("dw")))

        save = styled_button("Kaydet")
        content.add_widget(save)
        popup = Popup(title="Program kuralları", content=content, size_hint=(0.94, None))
        self._rules_popup = popup
        self._rules_step = step_in

        def fit_body(*_):
            from kivy.core.window import Window
            avail = Window.height * 0.9 - dp(150)
            body.height = max(dp(120), min(inner.height, avail))
        inner.bind(height=fit_body)
        fit_body()

        def do_save(*_):
            goal_changed = sel["goal"] != core.program_goal(state)
            core.set_program_goal(state, sel["goal"])
            v = step_in.value
            kg = rules["defaultIncrementKg"] if v == init_disp else (to_storage_kg(v) if v else None)
            kw = {"progressionSessions": sel["ps"], "deloadWeeks": sel["dw"]}
            if kg is not None:
                kw["defaultIncrementKg"] = kg
            try:
                core.set_program_rules(state, **kw)
            except ValueError:
                toast(app, "Geçerli değer gir")
                return
            prog["daysPerWeek"] = int(sel["days"])
            if goal_changed:
                prof = core.GOALS[sel["goal"]]
                state.setdefault("settings", {})["restSeconds"] = core.clamp_rest_seconds(prof["rest"])
            app.save()
            popup.dismiss(animation=False)
            toast(app, "Program kuralları kaydedildi")
            self.render(keep_scroll=True)

        save.bind(on_release=do_save)
        fit_popup_to_content(popup, content)
        popup.open(animation=False)
        return popup

    # ------------------------------------------------------------------
    # Programlar (coklu program)
    # ------------------------------------------------------------------
    def open_programs(self):
        app = App.get_running_app()
        state = app.state
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(14), size_hint_y=None)
        content.bind(minimum_height=content.setter("height"))
        popup = Popup(title="Programlar", content=content, size_hint=(0.94, None))

        def refresh():
            popup.dismiss(animation=False)
            self.render()
            self.open_programs()

        for prog, active in core.all_programs(state):
            row = ClickableRow(size_hint_y=None, height=dp(62), spacing=dp(8), padding=(dp(12), dp(8)))
            bg_rect(row, SELECTED if active else RAISED, radius=dp(14))
            txt = BoxLayout(orientation="vertical")
            txt.add_widget(label(prog.get("name") or "Program", size=15, bold=True, height=dp(22)))
            txt.add_widget(label(program_subtitle(prog), size=12, color=MUTED, height=dp(18)))
            row.add_widget(txt)
            if active:
                wrap = BoxLayout(size_hint=(None, None), size=(dp(60), dp(46)), padding=(0, dp(10)))
                wrap.add_widget(chip("Aktif", width=dp(60)))
                row.add_widget(wrap)
            else:
                rm = Button(text="Sil", size_hint=(None, None), size=(dp(44), dp(46)),
                            background_color=TRANSPARENT, color=DANGER, font_size=sp_(13))

                def do_delete(*_a, pid=prog["id"], nm=prog.get("name")):
                    def go():
                        core.delete_program(state, pid)
                        app.save()
                        refresh()
                    confirm_dialog("Programı Sil", f"\"{nm}\" programı silinsin mi? Antrenman geçmişin silinmez.",
                                   go, confirm_text="Sil")
                rm.bind(on_release=do_delete)
                row.add_widget(rm)

                def activate(*_a, pid=prog["id"], nm=prog.get("name")):
                    try:
                        core.activate_program(state, pid)
                    except ValueError:
                        toast(app, "Antrenman sürerken program değiştirilemez")
                        return
                    app.save()
                    popup.dismiss(animation=False)
                    toast(app, f"Aktif program: {nm}")
                    self.render()
                    self.ps().render()
                row.bind(on_release=activate)
            row.program_id = prog["id"]
            content.add_widget(row)

        content.add_widget(label("Bir programa dokununca aktif olur. Antrenman geçmişin programdan "
                                 "bağımsızdır, değiştirince kaybolmaz.", size=12, color=FAINT))
        tools = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
        ren = styled_button("Adını değiştir", color=RAISED, text_color=TEXT, height=dp(44), font_size=sp_(14))
        dup = styled_button("Kopyala", color=RAISED, text_color=TEXT, height=dp(44), font_size=sp_(14))
        ren.bind(on_release=lambda *_: (popup.dismiss(animation=False), self.open_rename_program()))

        def do_dup(*_):
            core.duplicate_program(state, core.active_program_id(state))
            app.save()
            refresh()
        dup.bind(on_release=do_dup)
        tools.add_widget(ren)
        tools.add_widget(dup)
        content.add_widget(tools)
        new_btn = styled_button("+ Yeni program")
        new_btn.bind(on_release=lambda *_: (popup.dismiss(animation=False), self.open_wizard()))
        content.add_widget(new_btn)
        fit_popup_to_content(popup, content)
        popup.open(animation=False)
        return popup

    def open_rename_program(self):
        app = App.get_running_app()
        state = app.state
        content = BoxLayout(orientation="vertical", spacing=dp(10), padding=dp(14), size_hint_y=None)
        content.bind(minimum_height=content.setter("height"))
        name_in = exercise_search_input(hint="Program adı")
        name_in.text = state["program"].get("name") or ""
        content.add_widget(name_in)
        save = styled_button("Kaydet")
        content.add_widget(save)
        popup = Popup(title="Programın adı", content=content, size_hint=(0.92, None))

        def do_save(*_):
            try:
                core.rename_program(state, core.active_program_id(state), name_in.text)
            except ValueError:
                toast(app, "Bir ad gir")
                return
            app.save()
            popup.dismiss(animation=False)
            self.render()

        save.bind(on_release=do_save)
        fit_popup_to_content(popup, content)
        popup.open(animation=False)
        return popup

    # ------------------------------------------------------------------
    # Yeni program sihirbazi (3 adim)
    # ------------------------------------------------------------------
    def open_wizard(self):
        app = App.get_running_app()
        st = {"step": 1, "goal": core.program_goal(app.state), "split": "upperlower", "days": 4}
        content = BoxLayout(orientation="vertical", spacing=dp(10), padding=dp(14))
        popup = Popup(title="Yeni program", content=content, size_hint=(0.95, 0.9))
        self._wizard = {"popup": popup, "state": st}

        def option(title, desc, badge, selected, on_pick):
            row = ClickableRow(size_hint_y=None, height=dp(66), spacing=dp(10), padding=(dp(12), dp(8)))
            bg_rect(row, SELECTED if selected else RAISED, radius=dp(14))
            dot = LineIcon(kind="check" if selected else "none", color=list(ACCENT),
                           size_hint=(None, None), size=(dp(22), dp(22)))
            dwrap = BoxLayout(orientation="vertical", size_hint_x=None, width=dp(22))
            dwrap.add_widget(Widget())
            dwrap.add_widget(dot)
            dwrap.add_widget(Widget())
            row.add_widget(dwrap)
            t = BoxLayout(orientation="vertical")
            t.add_widget(label(title, size=15, bold=True, height=dp(22)))
            t.add_widget(label(desc, size=12, color=MUTED, height=dp(18)))
            row.add_widget(t)
            if badge:
                wrap = BoxLayout(size_hint=(None, None), size=(dp(70), dp(50)), padding=(0, dp(12)))
                wrap.add_widget(chip(badge, bg=None if selected else CARD, fg=None if selected else MUTED,
                                     width=dp(70)))
                row.add_widget(wrap)
            row.bind(on_release=lambda *_: on_pick())
            row.option_title = title
            return row

        def draw():
            content.clear_widgets()
            step = st["step"]
            bars = BoxLayout(size_hint_y=None, height=dp(6), spacing=dp(6))
            for i in range(1, 4):
                b = Widget()
                bg_rect(b, ACCENT if i <= step else RAISED, radius=dp(3))
                bars.add_widget(b)
            content.add_widget(label(f"Adım {step}/3", size=12, color=MUTED, height=dp(16)))
            content.add_widget(bars)
            body = BoxLayout(orientation="vertical", spacing=dp(8), size_hint_y=None)
            body.bind(minimum_height=body.setter("height"))
            sv = ScrollView(do_scroll_x=False, bar_width=dp(3))
            sv.add_widget(body)

            def pick(key, value):
                st[key] = value
                if key == "split":
                    # gun sayisini sablona uygun bir degere cek
                    n_tpl = len(core.SPLITS[value]["days"])
                    if n_tpl and st["days"] > n_tpl:
                        st["days"] = n_tpl
                    if value == "ppl" and st["days"] < 3:
                        st["days"] = 3
                draw()

            if step == 1:
                body.add_widget(heading("Hedefin ne?", size=24, height=dp(36)))
                descs = {"hypertrophy": "Kas kütlesi · 8–12 tekrar · orta dinlenme",
                         "strength": "En yüksek güç · 3–6 tekrar · uzun dinlenme",
                         "mixed": "İkisi birden · 6–10 tekrar"}
                for g in core.GOAL_ORDER:
                    body.add_widget(option(core.GOALS[g]["label"], descs[g], None, st["goal"] == g,
                                           lambda g=g: pick("goal", g)))
            elif step == 2:
                body.add_widget(heading("Bölünme ve gün sayısı", size=24, height=dp(36)))
                prof = core.GOALS[st["goal"]]
                body.add_widget(label(f"Hedef: {prof['label']} · {prof['rep_min']}–{prof['rep_max']} tekrar",
                                      size=13, color=MUTED, height=dp(18)))
                for sp in core.SPLIT_ORDER:
                    info = core.SPLITS[sp]
                    body.add_widget(option(info["label"], info["desc"], info["days_hint"], st["split"] == sp,
                                           lambda sp=sp: pick("split", sp)))
                body.add_widget(caption("HAFTADA KAÇ GÜN?"))
                body.add_widget(self._choices([(n, str(n)) for n in range(2, 7)], st["days"],
                                              lambda v: st.__setitem__("days", v)))
            else:
                prog = core.build_program("", st["goal"], st["split"], st["days"])
                st["preview"] = prog
                body.add_widget(heading("Hareketler", size=24, height=dp(36)))
                body.add_widget(label(f"{prog['name']} · {len(prog['days'])} gün. Oluşturduktan sonra "
                                      "Düzenle'den istediğin hareketi değiştirebilirsin.", size=13, color=MUTED))
                for d in prog["days"]:
                    c = Card(size_hint_y=None)
                    c.spacing = dp(2)
                    c.bind(minimum_height=c.setter("height"))
                    c.add_widget(label(d["name"], size=15, bold=True, height=dp(22)))
                    if not d["exercises"]:
                        c.add_widget(label("Boş gün - hareketleri sonra eklersin.", size=12.5, color=FAINT, height=dp(18)))
                    for e in d["exercises"]:
                        r = BoxLayout(size_hint_y=None, height=dp(24))
                        r.add_widget(label(e["name"], size=13.5, height=dp(20)))
                        r.add_widget(mono_label(target_label(e), size=12.5, color=MUTED, halign="right",
                                                size_hint_x=None, width=dp(96), height=dp(20)))
                        c.add_widget(r)
                    body.add_widget(c)
            content.add_widget(sv)

            nav_row = BoxLayout(size_hint_y=None, height=dp(50), spacing=dp(8))
            back = styled_button("Geri" if step > 1 else "Vazgeç", color=RAISED, text_color=TEXT,
                                 size_hint_x=0.4, height=dp(50))
            nxt = styled_button("Devam" if step < 3 else "Programı oluştur", height=dp(50))
            back.bind(on_release=lambda *_: (popup.dismiss(animation=False) if step == 1 else go(step - 1)))
            nxt.bind(on_release=lambda *_: (go(step + 1) if step < 3 else create()))
            nav_row.add_widget(back)
            nav_row.add_widget(nxt)
            content.add_widget(nav_row)

        def go(step):
            st["step"] = step
            draw()

        def create():
            state = app.state
            activate = not state.get("activeSession")
            prog = core.create_program(state, "", st["goal"], st["split"], st["days"], activate=activate)
            app.save()
            popup.dismiss(animation=False)
            toast(app, f"Program oluşturuldu: {prog['name']}" if activate
                  else "Program oluşturuldu · antrenman bitince Programlar'dan seç")
            self.edit_mode = False
            self.render()
            self.ps().render()

        self._wizard["go"] = go
        self._wizard["create"] = create
        draw()
        popup.open(animation=False)
        return popup
