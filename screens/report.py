"""
TONAJ - Gelisim ekrani (eski adi "Rapor"; ekran adi "report" olarak kaldi).

Sporcunun gelisimini tek yerde gosterir:
  - Deload zamani geldiyse uyari (core.deload_advice)
  - Bu haftanin ozeti (tonaj, antrenman, gercek rekor sayisi)
  - Son 8 haftanin tonaj trendi
  - Kas grubu basina SON 7 GUNDEKI calisma seti ve hedef araliga gore durum
    (core.weekly_volume_status)
  - Hareket basina gelisim durumu (gelisiyor / duraklama / ara verildi ...);
    dokununca tahmini 1TM grafigi (core.exercise_progress)
  - Son rekorlar (hareketin ilk kaydi rekor sayilmaz)
"""
from datetime import datetime as _dt

from kivy.app import App
from kivy.uix.screenmanager import Screen
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.popup import Popup
from kivy.uix.behaviors import ButtonBehavior
from kivy.metrics import dp

import core
from shared import (
    MUTED, TEXT, ACCENT, DANGER, STEEL, FAINT, RAISED,
    weight_unit, to_display_weight, fmt_weight, Card, label, mono_label, WeeklyBarChart,
    styled_button, fit_popup_to_content, toast, heading,
)

STATUS_TEXT = {"up": "gelişiyor", "down": "düşüşte", "flat": "sabit", "stall": "duraklama",
               "break": "ara verildi", "new": "yeni"}
STATUS_COLOR = {"up": TEXT, "down": DANGER, "flat": MUTED, "stall": DANGER,
                "break": MUTED, "new": MUTED}
STATUS_HELP = {
    "up": "Son 2 antrenmanın en iyisi, ondan önceki 2 antrenmana göre arttı.",
    "down": "Performans önceki antrenmanların gerisinde. Uyku, beslenme ve toparlanmayı kontrol et.",
    "flat": "Belirgin bir değişim yok.",
    "stall": "Aynı ağırlıkta bir süredir yeni en iyi yok. Öneri satırındaki yönlendirmeyi izle; "
             "birkaç hareket birden duraklıyorsa deload zamanı olabilir.",
    "break": "Bu hareketi 14 günden uzun süredir yapmadın; hafif başlayıp toparlan.",
    "new": "Gelişimi görmek için en az 2 antrenman gerekiyor.",
}
VOLUME_TEXT = {"low": "az", "ok": "ideal", "high": "fazla"}


class _TapCard(ButtonBehavior, Card):
    pass


def _date(ms):
    return _dt.fromtimestamp(ms / 1000).strftime("%d.%m")


def _value_text(p, value):
    if p["metric"] == "reps":
        return f"{int(value)} tekrar"
    return fmt_weight(value)


def _short_num(v):
    """Dar grafik sutunlarina sigsin: 12888.8 -> 12.9k, 860.5 -> 861."""
    if v >= 10000:
        return f"{v / 1000:.1f}k"
    if v >= 100:
        return f"{v:.0f}"
    return f"{v:g}"


def section(text):
    return label(text, size=14, color=MUTED, bold=True, height=dp(26))


class ReportScreen(Screen):
    def on_pre_enter(self):
        self.render()

    def render(self):
        app = App.get_running_app()
        state = app.state
        self.clear_widgets()
        scroll = ScrollView()
        col = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(10),
                        padding=[dp(14), dp(14), dp(14), dp(20)])
        col.bind(minimum_height=col.setter("height"))
        col.add_widget(heading("Gelişim", size=26, height=dp(40)))

        if not state["history"]:
            col.add_widget(label("Henüz veri yok. İlk antrenmanını kaydedince gelişimin burada görünecek.",
                                 color=MUTED))
            scroll.add_widget(col)
            self.add_widget(scroll)
            return

        now = core.now_ms()
        advice = core.deload_advice(state, now)
        if advice["recommend"]:
            col.add_widget(self.deload_card(advice))

        cur_key = core.period_key(now, "week")
        week = [s for s in state["history"] if core.period_key(s["startedAt"], "week") == cur_key]
        tonnage = sum(core.session_tonnage(s) for s in week)
        prs = [p for p in core.compute_all_prs(state)
               if core.period_key(p["date"], "week") == cur_key and not p.get("first")]

        stats = Card(size_hint_y=None, height=dp(84), orientation="horizontal", spacing=dp(4))

        def stat_cell(value, unit_label):
            cell = BoxLayout(orientation="vertical")
            cell.add_widget(mono_label(value, size=22, color=TEXT, bold=True, halign="center", height=dp(32)))
            cell.add_widget(label(unit_label, size=14, color=MUTED, halign="center", height=dp(18)))
            return cell
        stats.add_widget(stat_cell(f"{to_display_weight(tonnage):g}", f"{weight_unit()} bu hafta"))
        stats.add_widget(stat_cell(str(len(week)), "antrenman"))
        stats.add_widget(stat_cell(str(len(prs)), "yeni rekor"))
        col.add_widget(stats)

        # Son 8 hafta tonaj trendi (calisilmayan haftalar 0 olarak gorunur).
        trend = core.weekly_tonnage_trend(state, weeks=8)
        col.add_widget(section("SON 8 HAFTA - TONAJ TRENDİ"))
        chart_card = Card(size_hint_y=None, height=dp(130) + dp(24))
        points = [{"label": _date(p["weekStart"]), "value": to_display_weight(p["tonnage"]),
                   "highlight": i == len(trend) - 1} for i, p in enumerate(trend)]
        chart_card.add_widget(WeeklyBarChart(points, value_fmt=_short_num))
        col.add_widget(chart_card)

        self.add_volume(col, state, now)
        self.add_exercises(col, state, now)
        self.add_prs(col, state)

        scroll.add_widget(col)
        self.add_widget(scroll)

    # ---- Deload ----
    def deload_card(self, advice):
        app = App.get_running_app()
        card = Card(size_hint_y=None, orientation="vertical", spacing=dp(6))
        title = label("DELOAD ZAMANI", size=15, bold=True, color=ACCENT, height=dp(22))
        why = label(" · ".join(advice["reasons"]), size=14, color=TEXT)
        how = label("Program'dan bir günü \"Deload\" ile başlat: set sayısı azalır, ağırlığı "
                    "yaklaşık %10-20 hafiflet. Bir hafta sonra normale dön.", size=13, color=MUTED)
        btn = styled_button("Bu hafta değil", color=RAISED, text_color=TEXT, height=dp(40))

        def snooze(*_):
            core.snooze_deload(app.state)
            app.save()
            toast(app, "Deload uyarısı 1 hafta ertelendi")
            self.render()
        btn.bind(on_release=snooze)
        for w in (title, why, how, btn):
            card.add_widget(w)
        # Yukseklik icerige gore (padding + bosluklar dahil): metin sarildikca buyur,
        # ustte bos alan kalmaz.
        card.bind(minimum_height=card.setter("height"))
        return card

    # ---- Haftalik hacim ----
    def add_volume(self, col, state, now):
        vol = core.weekly_volume_status(state, now)
        if not vol["items"]:
            return
        lo, hi = vol["range"]
        goal = core.GOALS[core.program_goal(state)]["label"]
        col.add_widget(section("KAS GRUBU HACMİ · SON 7 GÜN"))
        note = (f"Hedef: kas grubu başına haftada {lo}-{hi} çalışma seti ({goal})."
                + (" Bu hafta deload yaptın, düşük hacim normal." if vol["deload_week"] else ""))
        col.add_widget(label(note, size=12, color=FAINT))
        for it in vol["items"]:
            status = it["status"]
            color = {"low": DANGER, "ok": TEXT, "high": STEEL}[status]
            if vol["deload_week"]:
                color = MUTED
            bar = Card(size_hint_y=None, height=dp(36), orientation="horizontal")
            bar.add_widget(label(it["group"], size=14, height=dp(20)))
            bar.add_widget(mono_label(f"{it['sets']} set · {VOLUME_TEXT[status]}", size=14, color=color,
                                      halign="right", height=dp(20)))
            col.add_widget(bar)

    # ---- Hareket gelisimi ----
    def add_exercises(self, col, state, now):
        items = core.progress_overview(state, now)
        if not items:
            return
        col.add_widget(section("HAREKETLER · GELİŞİM"))
        col.add_widget(label("Tahmini 1TM (tek tekrar maksimum) ile ölçülür. Ayrıntı için dokun.",
                             size=12, color=FAINT))
        for p in items:
            row = _TapCard(size_hint_y=None, height=dp(60), orientation="horizontal", spacing=dp(8))
            row.bind(on_release=lambda _w, nm=p["name"]: self.open_exercise(nm))
            row.progress_name = p["name"]
            info = BoxLayout(orientation="vertical")
            info.add_widget(label(p["name"], size=14, bold=True, height=dp(20)))
            st_txt = STATUS_TEXT[p["status"]]
            if p["status"] in ("up", "down", "flat") and p["change_pct"]:
                st_txt += f" · {p['change_pct']:+g}%"
            info.add_widget(mono_label(st_txt, size=13, color=STATUS_COLOR[p["status"]], height=dp(18)))
            row.add_widget(info)
            right = BoxLayout(orientation="vertical", size_hint_x=None, width=dp(96))
            right.add_widget(mono_label(_value_text(p, p["best"]), size=14, color=TEXT, bold=True,
                                        halign="right", height=dp(20)))
            right.add_widget(label("en iyi 1TM" if p["metric"] == "e1rm" else "en iyi", size=12,
                                   color=MUTED, halign="right", height=dp(16)))
            row.add_widget(right)
            col.add_widget(row)

    def open_exercise(self, name):
        app = App.get_running_app()
        p = core.exercise_progress(app.state, name)
        if not p:
            return None
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10), size_hint_y=None)
        content.bind(minimum_height=content.setter("height"))
        pts = p["points"][-10:]
        chart_pts = [{"label": _date(pt["date"]),
                      "value": pt["value"] if p["metric"] == "reps" else round(to_display_weight(pt["value"]), 1),
                      "highlight": i == len(pts) - 1} for i, pt in enumerate(pts)]
        content.add_widget(label("Son antrenmanlar · " + ("en iyi tekrar" if p["metric"] == "reps"
                                                          else f"tahmini 1TM ({weight_unit()})"),
                                 size=12, color=MUTED, height=dp(18)))
        content.add_widget(WeeklyBarChart(chart_pts, value_fmt=lambda v: f"{v:g}"))
        st = p["status"]
        lines = [f"Durum: {STATUS_TEXT[st]}" + (f" ({p['change_pct']:+g}%)" if st in ("up", "down", "flat") else ""),
                 STATUS_HELP[st],
                 f"En iyi: {_value_text(p, p['best'])} · {p['sessions']} antrenman · son: {_date(p['last'])}"]
        for i, t in enumerate(lines):
            content.add_widget(label(t, size=13, color=STATUS_COLOR[st] if i == 0 else TEXT))
        close = styled_button("Kapat", color=RAISED, text_color=TEXT, height=dp(44))
        content.add_widget(close)
        popup = Popup(title=name, content=content, size_hint=(0.92, None))
        close.bind(on_release=lambda *_: popup.dismiss(animation=False))
        fit_popup_to_content(popup, content)
        popup.open(animation=False)
        return popup

    # ---- Rekorlar ----
    def add_prs(self, col, state):
        prs = core.recent_prs(state, limit=8)
        if not prs:
            return
        col.add_widget(section("SON REKORLAR"))
        for pr in prs:
            row = Card(size_hint_y=None, height=dp(36), orientation="horizontal", spacing=dp(8))
            row.add_widget(mono_label(_date(pr["date"]), size=13, color=MUTED, height=dp(20),
                                      width=dp(52)))
            row.add_widget(label(pr["name"], size=14, height=dp(20)))
            row.add_widget(mono_label(fmt_weight(pr["weight"]), size=14, color=ACCENT, bold=True,
                                      halign="right", height=dp(20), width=dp(84)))
            col.add_widget(row)
