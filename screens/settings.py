"""
TONAJ - Ayarlar ekrani (Task 18 refactor: main.py'den ayrildi).

Birim sistemi (kg/lb), yedekleme (disa aktar/geri yukle), tum verileri
sifirlama ve "Hakkinda" (surum/build damgasi) bolumlerini barindirir.
Davranis main.py'deki halinden HICBIR sekilde degismedi - bu SAF bir
tasima (bkz. shared.py basindaki Task 18 notu).

NOT (APP_VERSION/BUILD_STAMP): main.py'de TANIMLI KALDILAR (bkz. o
dosyadaki/CI is akisindaki KOK NEDEN notu - sed script'i main.py
icerigini arar) - TonajApp.build() bunlari app.app_version/
app.build_stamp olarak App ornegine ISLIYOR, bu ekran de degerleri
buradan (app uzerinden) okuyor - main.py'yi buraya import ETMEDEN
(dairesel import'tan kacinmak icin main.py bu modulu ICE ALDIGI icin
bu modul main.py'yi geri import edemez).
"""
import os
import json
from kivy.app import App
from kivy.uix.screenmanager import Screen
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.scrollview import ScrollView
from kivy.clock import Clock
from kivy.utils import platform

import core
from shared import (
    RAISED, TEXT, MUTED, FAINT, SELECTED, DANGER,
    weight_unit, font_scale, FONT_SCALE_CHOICES,
    confirm_dialog, styled_button, label, toast, dp,
    make_stepper, round_display_weight, to_display_weight, to_storage_kg,
    Card, heading, fmt_clock,
)


class SettingsScreen(Screen):
    # Android'in Storage Access Framework (SAF) sonuc kodlari - iki farkli
    # islem (disa aktar / ice aktar) icin ayri kodlar, ayni anda ikisi de
    # tetiklenirse birbirine karismasin diye.
    _REQ_EXPORT = 4001
    _REQ_IMPORT = 4002

    def on_pre_enter(self):
        self.render()

    def section_header(self, text):
        return label(text, size=13, color=MUTED, bold=True, height=dp(22))

    def _card(self, title):
        card = Card(size_hint_y=None)
        card.spacing = dp(8)
        card.bind(minimum_height=card.setter("height"))
        card.add_widget(self.section_header(title))
        return card

    def _choice_row(self, options, current, on_pick):
        """Secenek dugmeleri satiri: secili olan sakin gri (SELECTED)."""
        row = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(8))
        for value, text in options:
            btn = styled_button(text, color=SELECTED if value == current else RAISED, text_color=TEXT,
                                height=dp(42))
            btn.bind(on_release=lambda *_, v=value: on_pick(v))
            row.add_widget(btn)
        return row

    def _hint(self, text):
        return label(text, color=FAINT, size=12.5)

    def set_goal(self, goal):
        """Antrenman hedefi: hedefi girilmemis hareketlerin tekrar araligi, buyuk
        adim esigi ve onerilen dinlenme suresi buna gore."""
        app = App.get_running_app()
        if core.program_goal(app.state) == goal:
            return
        core.set_program_goal(app.state, goal)
        prof = core.GOALS[goal]
        # Hedef degisince onerilen dinlenme suresi de ona gecer.
        app.state.setdefault("settings", {})["restSeconds"] = core.clamp_rest_seconds(prof["rest"])
        app.save()
        toast(app, f"Hedef: {prof['label']} · dinlenme {fmt_clock(prof['rest'])}")
        self.render()

    def render(self):
        app = App.get_running_app()
        settings = app.state.setdefault("settings", {})
        self.clear_widgets()
        scroll = ScrollView()
        col = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(12),
                        padding=[dp(14), dp(14), dp(14), dp(20)])
        col.bind(minimum_height=col.setter("height"))
        col.add_widget(heading("Ayarlar", size=26, height=dp(40)))

        def set_and_render(key, value):
            settings[key] = value
            app.save()
            self.render()

        # ---- Antrenman ----
        card = self._card("ANTRENMAN")
        goal = core.program_goal(app.state)
        prof = core.GOALS[goal]
        card.add_widget(label("Hedef", size=14, color=TEXT, height=dp(20)))
        card.add_widget(self._choice_row([(g, core.GOALS[g]["label"]) for g in core.GOAL_ORDER],
                                         goal, self.set_goal))
        card.add_widget(self._hint(
            f"Hedefi girilmemiş hareketlerde {prof['rep_min']}-{prof['rep_max']} tekrar, dinlenme "
            f"{fmt_clock(prof['rest'])}. Hareket başına hedef girersen o geçerli olur."))

        card.add_widget(label("Artış için gereken antrenman", size=14, color=TEXT, height=dp(20)))
        need = 1 if settings.get("progressionSessions") == 1 else 2
        card.add_widget(self._choice_row([(1, "1 ANTRENMAN"), (2, "2 ANTRENMAN")], need,
                                         lambda v: set_and_render("progressionSessions", v)))
        card.add_widget(self._hint("Ağırlık artışı için tüm setlerde tavan tekrara üst üste kaç "
                                   "antrenman ulaşman gerektiği. 2 daha kontrollüdür."))

        card.add_widget(label("Antrenman sonu \"Nasıldı?\" sorusu", size=14, color=TEXT, height=dp(20)))
        ask = settings.get("askFeel", True) is not False
        card.add_widget(self._choice_row([(True, "AÇIK"), (False, "KAPALI")], ask,
                                         lambda v: set_and_render("askFeel", v)))

        # Varsayilan artis adimi: degistikce aninda kaydedilir.
        default_kg = core.default_increment_kg(app.state)
        unit = weight_unit()
        initial = round_display_weight(to_display_weight(default_kg))
        mn, mx, st_ = (0.5, 110.0, 0.5) if unit == "lb" else (core.MIN_INCREMENT_STEP_KG, core.MAX_INCREMENT_STEP_KG, 0.25)

        def save_default_step(v):
            if v is None:
                return
            kg = default_kg if v == initial else to_storage_kg(v)
            try:
                core.set_default_increment_kg(app.state, kg)
            except ValueError:
                return
            app.save()

        step_in = make_stepper(f"Varsayılan artış adımı ({unit})", initial, step=st_,
                               decimals=True, min_val=mn, max_val=mx, on_change=save_default_step)
        self._default_step_stepper = step_in
        card.add_widget(step_in)
        card.add_widget(self._hint("Makinesi farklı artan hareketler için adımı hareketin Hedef "
                                   "penceresinden ya da Hareketler ekranından ayrıca verebilirsin."))
        col.add_widget(card)

        # ---- Gorunum ----
        card = self._card("GÖRÜNÜM")
        card.add_widget(label("Ağırlık birimi", size=14, color=TEXT, height=dp(20)))
        card.add_widget(self._choice_row([("kg", "KG"), ("lb", "LB")], weight_unit(),
                                         lambda v: set_and_render("weightUnit", v)))
        card.add_widget(self._hint("Kayıtlı veri her zaman kg olarak tutulur; birim değiştirmek "
                                   "geçmişi bozmaz."))
        card.add_widget(label("Yazı boyutu", size=14, color=TEXT, height=dp(20)))
        cur_scale = font_scale()
        cur_val = next((v for _, v in FONT_SCALE_CHOICES if abs(v - cur_scale) < 0.001), None)
        card.add_widget(self._choice_row([(v, n) for n, v in FONT_SCALE_CHOICES], cur_val,
                                         lambda v: set_and_render("fontScale", v)))
        col.add_widget(card)

        # ---- Yedekleme ----
        card = self._card("YEDEKLEME")
        last_backup = settings.get("lastBackupAt")
        if last_backup:
            from datetime import datetime
            dt = datetime.fromtimestamp(last_backup / 1000)
            info_txt = f"Son yedek: {dt.strftime('%d.%m.%Y %H:%M')}"
        else:
            info_txt = "Henüz hiç yedek almadın."
        card.add_widget(label(info_txt, color=TEXT, size=14, height=dp(20)))
        export_btn = styled_button("Yedeği Dışa Aktar")
        export_btn.bind(on_release=lambda *_: self.export_backup())
        card.add_widget(export_btn)
        import_btn = styled_button("Yedekten Geri Yükle", color=RAISED, text_color=TEXT)
        import_btn.bind(on_release=lambda *_: self.confirm_import_backup())
        card.add_widget(import_btn)
        card.add_widget(self._hint("Dışa aktarırken kayıt yerini sen seçersin (İndirilenler, Drive...). "
                                   "Geri yükleme mevcut verinin yerine geçer; öncesinde otomatik "
                                   "güvenlik kopyası alınır."))
        col.add_widget(card)

        # ---- Veri ----
        card = self._card("VERİ")
        reset_btn = styled_button("Tüm Verileri Sıfırla", color=RAISED, text_color=DANGER)
        reset_btn.bind(on_release=lambda *_: self.confirm_reset_all())
        card.add_widget(reset_btn)
        card.add_widget(self._hint("Programını, geçmişini ve tüm kayıtlarını siler. Önce yedek al."))
        col.add_widget(card)

        col.add_widget(label(f"Tonaj · sürüm {app.app_version} · {app.build_stamp}", color=FAINT, size=12,
                             height=dp(18)))
        col.add_widget(label("Verilerin bu cihazda saklanıyor.", color=FAINT, size=12, height=dp(18)))

        scroll.add_widget(col)
        self.add_widget(scroll)

    def confirm_reset_all(self):
        app = App.get_running_app()

        def on_confirm():
            # Geri alinamaz islemden ONCE bellekteki en guncel verinin
            # otomatik guvenlik kopyasi (son 3 tanesi saklanir).
            core.make_safety_copy(app.state_path(), "pre-reset", state=app.state)
            app.state = core.default_state()
            app.state["muscleGroups"] = dict(core.MUSCLE_GROUP_DEFAULTS)
            app.save()
            self.render()
            toast(app, "Tüm veriler sıfırlandı")

        confirm_dialog(
            "Tüm Verileri Sıfırla",
            "TÜM programın, antrenman geçmişin ve ayarların KALICI olarak "
            "silinecek. Bu işlem GERİ ALINAMAZ. Devam etmeden önce yedek "
            "almanı öneririz. (Güvenlik için son hali telefonda otomatik "
            "saklanır.)",
            on_confirm, confirm_text="Evet, Sıfırla")

    # ------------------------------------------------------------------
    # DISA AKTAR (export) - Android'in "Storage Access Framework" (SAF)
    # dosya kaydetme dialogu ile: kullanici KENDI SECTIGI bir konuma
    # (Indirilenler, Drive, baska bir klasor...) kaydedebiliyor. Onceki
    # surum sadece uygulamanin kendi ozel/gizli klasorune yaziyordu -
    # kullanici Dosyalar uygulamasindan o dosyayi hicbir zaman goremiyordu.
    # ------------------------------------------------------------------
    def export_backup(self):
        app = App.get_running_app()
        import time
        fname = f"tonaj-yedek-{time.strftime('%Y-%m-%d')}.json"
        payload = json.dumps(app.state, ensure_ascii=False, indent=2).encode("utf-8")

        if platform != "android":
            # Masaustunde (test/gelistirme) SAF yok - dosya secici yerine
            # dogrudan calisma dizinine yaziyoruz ki en azindan islev test
            # edilebilsin. Gercek cihazda asagidaki android dali calisir.
            try:
                path = os.path.join(os.getcwd(), fname)
                with open(path, "wb") as f:
                    f.write(payload)
                app.state["settings"]["lastBackupAt"] = core.now_ms()
                app.save()
                self.render()
                toast(app, f"Yedek kaydedildi: {path}")
            except Exception as e:
                toast(app, f"Yedekleme hatası: {e}")
            return

        try:
            from jnius import autoclass
            from android import activity

            Intent = autoclass("android.content.Intent")
            Activity = autoclass("android.app.Activity")
            PythonActivity = autoclass("org.kivy.android.PythonActivity")

            intent = Intent(Intent.ACTION_CREATE_DOCUMENT)
            intent.addCategory(Intent.CATEGORY_OPENABLE)
            intent.setType("application/json")
            intent.putExtra(Intent.EXTRA_TITLE, fname)

            def on_result(request_code, result_code, data_intent):
                if request_code != self._REQ_EXPORT:
                    return
                activity.unbind(on_activity_result=on_result)
                if result_code != Activity.RESULT_OK or data_intent is None:
                    Clock.schedule_once(lambda *_: toast(app, "Dışa aktarma iptal edildi"))
                    return
                try:
                    uri = data_intent.getData()
                    resolver = PythonActivity.mActivity.getContentResolver()
                    out_stream = resolver.openOutputStream(uri, "wt")
                    out_stream.write(payload)
                    out_stream.flush()
                    out_stream.close()
                    app.state["settings"]["lastBackupAt"] = core.now_ms()
                    app.save()

                    def _done(*_):
                        self.render()
                        toast(app, "Yedek kaydedildi")
                    Clock.schedule_once(_done)
                except Exception as e:
                    # NOT: Python 3'te "except ... as e" blogu bitince e
                    # OTOMATIK silinir - asagidaki gibi bir lambda'nin
                    # icinde dogrudan e'yi yakalamaya calissaydik, lambda
                    # (Clock tarafindan) daha SONRA cagrildiginda "e" artik
                    # yok olmus olacagindan NameError firlatirdi. Once
                    # duz bir yerel degiskene (err) kopyalayip lambda'nin
                    # ONU yakalamasini sagliyoruz.
                    err = e
                    Clock.schedule_once(lambda *_: toast(app, f"Yedekleme hatası: {err}"))

            activity.bind(on_activity_result=on_result)
            PythonActivity.mActivity.startActivityForResult(intent, self._REQ_EXPORT)
        except Exception as e:
            toast(app, f"Yedekleme başlatılamadı: {e}")

    # ------------------------------------------------------------------
    # ICE AKTAR (import) - kullanicinin SECTIGI bir .json yedek dosyasini
    # okuyup MEVCUT tum uygulama verisinin (program, gecmis, hareketler...)
    # YERINE koyar. Yikici bir islem oldugu icin once onay istiyoruz.
    # ------------------------------------------------------------------
    MAX_IMPORT_BYTES = 20 * 1024 * 1024

    def apply_import(self, raw):
        """Secilen yedegin ham baytlarini dogrulayip mevcut verinin YERINE koyar.
        Hata olursa mevcut veriye DOKUNMAZ, Turkce bir toast gosterir."""
        app = App.get_running_app()
        try:
            data = json.loads(raw.decode("utf-8-sig"))
            new_state = core.prepare_import(data)
        except (ValueError, UnicodeDecodeError) as e:
            toast(app, f"Geri yükleme hatası: {e}")
            return
        core.make_safety_copy(app.state_path(), "pre-import", state=app.state)
        app.state = new_state
        app.save()
        self.render()
        toast(app, "Yedek geri yüklendi")

    def confirm_import_backup(self):
        confirm_dialog(
            "Yedekten Geri Yükle",
            "Bir yedek dosyası seçeceksin. Seçtiğin dosyadaki veri, bu "
            "cihazdaki TÜM mevcut programın/geçmişin/kayıtların YERİNE "
            "geçecek. (Güvenlik için mevcut verinin son hali telefonda otomatik "
            "saklanır.) Devam edilsin mi?",
            self.import_backup, confirm_text="Devam Et")

    def import_backup(self):
        app = App.get_running_app()

        if platform != "android":
            toast(app, "Bu özellik şu an sadece Android'de kullanılabilir")
            return

        try:
            from jnius import autoclass
            from android import activity

            Intent = autoclass("android.content.Intent")
            Activity = autoclass("android.app.Activity")
            PythonActivity = autoclass("org.kivy.android.PythonActivity")

            intent = Intent(Intent.ACTION_OPEN_DOCUMENT)
            intent.addCategory(Intent.CATEGORY_OPENABLE)
            # "*/*" kullaniyoruz: bazi dosya yoneticileri .json'u
            # "application/json" olarak degil "text/plain" gibi farkli bir
            # mime ile isaretliyor - tur kisitlarsak kullanici kendi yedek
            # dosyasini listede goremeyebilirdi. Icerigi zaten kendimiz
            # dogruluyoruz (asagida).
            intent.setType("*/*")

            def on_result(request_code, result_code, data_intent):
                if request_code != self._REQ_IMPORT:
                    return
                activity.unbind(on_activity_result=on_result)
                if result_code != Activity.RESULT_OK or data_intent is None:
                    Clock.schedule_once(lambda *_: toast(app, "Geri yükleme iptal edildi"))
                    return
                try:
                    uri = data_intent.getData()
                    resolver = PythonActivity.mActivity.getContentResolver()
                    input_stream = resolver.openInputStream(uri)

                    BufferedInputStream = autoclass("java.io.BufferedInputStream")
                    ByteArrayOutputStream = autoclass("java.io.ByteArrayOutputStream")
                    buffered = BufferedInputStream(input_stream)
                    byte_out = ByteArrayOutputStream()
                    chunk = bytearray(8192)
                    total = 0
                    while True:
                        n = buffered.read(chunk, 0, len(chunk))
                        if n == -1:
                            break
                        total += n
                        if total > self.MAX_IMPORT_BYTES:
                            buffered.close()
                            raise ValueError("dosya çok büyük (en fazla 20 MB) - yanlış dosyayı seçmiş olabilirsin")
                        byte_out.write(chunk, 0, n)
                    raw = bytes(byte_out.toByteArray())
                    buffered.close()
                    # Isleme (JSON parse + state degistirme) Android UI
                    # thread'inde DEGIL, Kivy ana thread'inde yapilir.
                    Clock.schedule_once(lambda *_: self.apply_import(raw))
                except Exception as e:
                    # bkz. export_backup()'taki ayni desendeki not: Clock
                    # tarafindan sonra cagrilacak bir lambda "except as e"
                    # blogu bitince silinen e'yi degil, buradaki duz "err"
                    # kopyasini yakalamali.
                    err = e
                    Clock.schedule_once(lambda *_: toast(app, f"Geri yükleme hatası: {err}"))

            activity.bind(on_activity_result=on_result)
            PythonActivity.mActivity.startActivityForResult(intent, self._REQ_IMPORT)
        except Exception as e:
            toast(app, f"Geri yükleme başlatılamadı: {e}")
