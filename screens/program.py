"""
TONAJ - Program ekrani (Task 18 refactor: main.py'den ayrildi).

Kullaniciyi programini goruntuleyip duzenlemesine, gunlere hareket
ekleyip hedef belirlemesine ve antrenman oturumu baslatip
canli olarak set islemesine izin veren ekran. Davranis main.py'deki
halinden HICBIR sekilde degismedi - bu SAF bir tasima (bkz. shared.py
basindaki Task 18 notu).
"""
import time
from datetime import datetime

from kivy.app import App
from kivy.core.window import Window
from kivy.uix.screenmanager import Screen
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.button import Button
from kivy.uix.popup import Popup
from kivy.uix.togglebutton import ToggleButton
from kivy.uix.widget import Widget
from kivy.uix.label import Label
from kivy.graphics import Color, Rectangle, Line, RoundedRectangle
from kivy.metrics import dp
from kivy.clock import Clock
from kivy.uix.recycleview import RecycleView
from kivy.uix.recycleboxlayout import RecycleBoxLayout

import core
from shared import (
    RAISED, BORDER, TEXT, MUTED, FAINT, ACCENT_DARK, ACCENT, DANGER, STEEL, SELECTED, BG,
    TRANSPARENT, ICON_BTN_SIZE,
    weight_unit, to_display_weight, to_storage_kg, fmt_weight,
    bg_rect, fit_popup_to_content, confirm_dialog, Card, styled_button, label, sp_,
    make_stepper, mono_label, ClickableRow, _PickerRow, ACCENT_SOFT, LineIcon,
    toast, target_label, _find_scrollview, exercise_search_input, note_input,
    round_display_weight, fmt_clock, vibrate, make_increment_chooser, heading, chip, CARD, RADIUS,
)


SUGGEST_TEXT = {
    "ceiling": "geçen sefer tüm setlerde tavana ulaştın, ağırlık artırma zamanı",
    "ceiling-bw": "geçen sefer hedefi tuttun, bu sefer tekrar sayısını artırmayı dene",
    "below": "aynı ağırlık — geçen sefer bazı setler hedefin altında kaldı",
    "inrange": "aynı ağırlık — bu sefer aralığın tavanına ulaşmaya çalış",
}


def card_status(ex):
    """Hareket kartinin durumu: "done" (hedef set sayisi tamam), "active" (en az
    bir calisma seti var, hedef bitmedi) ya da "pending" (henuz calisma seti yok)."""
    working = [s for s in ex["sets"] if not s.get("isWarmup")]
    tsets = ex.get("targetSets")
    if tsets and len(working) >= tsets:
        return "done"
    return "active" if working else "pending"


def apply_card_status(card, status):
    """Karti duruma gore cizer: tamamlanan hareket sol kenarda vurgu cizgisi + biraz
    soluk, uzerinde calisilan hareket belirgin kenarlikli, siradaki normal.
    Sadece cizim: veriye/mantiga dokunmaz. Her rebuild'de yeniden cagrilabilir
    (eski cizim ve baglanti temizlenir)."""
    old = getattr(card, "_status_draw", None)
    if old is not None:
        card.unbind(pos=old, size=old)
        card._status_draw = None
    card.canvas.after.remove_group("status")
    card.opacity = 0.78 if status == "done" else 1
    if status == "pending":
        return

    def draw(*_):
        card.canvas.after.remove_group("status")
        with card.canvas.after:
            if status == "done":
                Color(*ACCENT, group="status")
                Rectangle(pos=(card.x, card.y + dp(6)), size=(dp(4), max(0, card.height - dp(12))), group="status")
            else:
                Color(TEXT[0], TEXT[1], TEXT[2], 0.55, group="status")
                Line(rounded_rectangle=(card.x, card.y, card.width, card.height, dp(8)),
                     width=dp(1.3), group="status")

    card._status_draw = draw
    card.bind(pos=draw, size=draw)
    draw()


def _kg_step_text(kg):
    v = round_display_weight(to_display_weight(kg))
    return f"{v:g}{weight_unit()}"


def _form_weight_step(state, name):
    """Set formundaki agirlik +/- adimi: HER hareket icin sabit 0.5 kg (lb modunda
    1 lb). Hareketin 'artis adimi' sadece ONERI icindir; hizli buyuk atlamalar icin
    degerin ustune dokunup dogrudan yazilir (sayi tus takimi)."""
    return 0.5 if weight_unit() == "kg" else 1


def suggest_text(ex):
    """Oneri satirinin aciklamasi: NEDEN bu oneri cikti (hangi kosul saglandi /
    ne eksik / ne yapilmali). Eski (bilgisiz) aktif seanslarda sabit metne duser."""
    reason = ex.get("suggestReason")
    info = ex.get("suggestInfo") or {}
    need = info.get("need") or 2
    streak = info.get("streak") or 0
    feel = info.get("feel")
    if reason == "return":
        txt = (f"{info.get('gap_days', 14)} gündür yapmadın · %{info.get('cut_pct', 5)} hafif başla, "
               "tekrarları geri getir")
    elif reason == "ceiling" and info:
        txt = f"artış zamanı: son {need} antrenmanda tüm setlerde tavana ulaştın"
        if info.get("step"):
            steps = info.get("steps") or 1
            txt += f" (+{_kg_step_text(info['step'] * steps)})"
            if steps > 1:
                txt += (" · kolay geldiği için büyük adım" if feel == "easy"
                        else f" · tavanın {info.get('overshoot', 0)} tekrar üstüne çıktığın için büyük adım")
    elif reason == "ceiling-wait":
        txt = (f"tavandasın ({streak}/{need} antrenman) · artış için tavana "
               f"{need - streak} antrenman daha ulaş")
        if feel == "hard":
            txt += " · çok zor geldiği için bir antrenman daha pekiştir"
    elif reason == "incomplete":
        txt = (f"tavan tamam ama aynı ağırlıkta {info.get('sets_done', 0)}/{info.get('sets_target')} set "
               "yapılmış · hedef setleri aynı ağırlıkla tamamla")
    elif reason == "backoff":
        txt = (f"{(info.get('since_best') or 3) + 1} antrenmandır yeni en iyi yok · yaklaşık %10 hafifle, "
               "tekrarları yeniden yukarı çıkar")
    else:
        txt = SUGGEST_TEXT.get(reason, "")
    if info.get("plateau") and reason != "backoff":
        txt += (f" · {(info.get('since_best') or 2) + 1} antrenmandır yeni en iyi yok: dinlenmeyi uzat, "
                "tekrarı artırmaya odaklan")
    if info.get("default_range"):
        goal = core.GOALS.get(info.get("goal") or core.DEFAULT_GOAL, core.GOALS[core.DEFAULT_GOAL])
        txt += (f" · {goal['label']} hedefinin aralığı "
                f"{info.get('rep_min', goal['rep_min'])}-{info.get('rep_max', goal['rep_max'])} kullanıldı")
    return txt


# Oneri satirindaki kisa etiket: ne yapilacagi tek bakista.
SUGGEST_TAG = {
    "ceiling": "↑ Artır", "ceiling-wait": "Aynı", "inrange": "Aynı", "below": "Aynı",
    "incomplete": "Aynı", "backoff": "↓ Hafifle", "return": "Hafif başla", "ceiling-bw": "Tekrar artır",
}


def suggest_tag(ex):
    reason = ex.get("suggestReason")
    tag = SUGGEST_TAG.get(reason, "")
    info = ex.get("suggestInfo") or {}
    if reason == "ceiling-wait" and info:
        tag += f" · {info.get('streak') or 0}/{info.get('need') or 2}"
    return tag


def session_summary(sess):
    """Bitmis antrenman ozeti: 'Tonaj 9408 kg · 9 set'."""
    sets = sum(1 for e in sess["exercises"] for st in e["sets"] if not st.get("isWarmup"))
    return f"{fmt_weight(core.session_tonnage(sess))} · {sets} set"


def elapsed_minutes(sess):
    started = sess.get("startedAt") or core.now_ms()
    return max(0, int((core.now_ms() - started) / 60000))


def progress_text(sess):
    exs = sess.get("exercises", [])
    done = sum(1 for e in exs if card_status(e) == "done")
    sets = sum(1 for e in exs for st in e["sets"] if not st.get("isWarmup"))
    return f"{done}/{len(exs)} hareket tamam · {sets} set · {elapsed_minutes(sess)} dk"


TR_DAYS = ("Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar")
TR_MONTHS = ("Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos",
             "Eylül", "Ekim", "Kasım", "Aralık")


class ProgramScreen(Screen):
    def __init__(self, **kw):
        super().__init__(**kw)
        # Antrenmana baslamadan once programa goz atarken (ozellikle telefonu
        # elinde tutarken/hareket halindeyken) sira degistirme/kopyalama/
        # hareket silme gibi YIKICI butonlar HER ZAMAN acik ve tek dokunusla
        # aninda uygulaniyordu - yanlislikla dokunmak programi bozabiliyordu.
        # Simdi varsayilan GORUNUM salt-okunur: sadece gun/hareket/hedef bilgisi
        # + BASLA gorunuyor. Bu duzenleme butonlari SADECE kullanici acikca
        # "Düzenle" moduna gecince ortaya cikiyor (bkz. render_planner/day_card).
        self.edit_mode = False

    def on_pre_enter(self):
        self.render()

    def render(self, keep_scroll=False):
        app = App.get_running_app()
        state = app.state
        prev = _find_scrollview(self)
        prev_scroll_y = prev.scroll_y if (keep_scroll and prev is not None) else None
        self.clear_widgets()
        root = BoxLayout(orientation="vertical")

        if state["activeSession"]:
            root.add_widget(self.render_active_session(state))
        else:
            root.add_widget(self.render_today(state))
        self.add_widget(root)
        # Program sekmesi aciksa (hedef/gun degisiklikleri oradan yapiliyor) onu da yenile.
        plan = self._plan()
        if plan is not None and plan.manager is not None and plan.manager.current == "plan":
            plan.render(keep_scroll=True)

        if prev_scroll_y is not None:
            new_scroll = _find_scrollview(self)
            if new_scroll is not None:
                def restore(*_):
                    new_scroll.scroll_y = prev_scroll_y
                Clock.schedule_once(restore, 0)

    def confirm_delete_day(self, day_id):
        app = App.get_running_app()

        def on_confirm():
            core.delete_program_day(app.state, day_id)
            app.save()
            self.render(keep_scroll=True)

        confirm_dialog("Günü Sil", "Bu günü silmek istediğine emin misin?", on_confirm)

    def _build_exercise_picker(self, title, on_pick):
        # KOK NEDEN ("Hareket Ekle"ye basinca donma hissi): bu fonksiyon
        # ONCEDEN, TEK bir dokunma/on_release cagrisinin icinde, kutuphanedeki
        # TUM hareketler icin (80'den fazla, simdi 217) tek tek Button widget'i
        # olusturup her birinin metnini SENKRON olarak font'tan dokup dokusuna
        # (texture) ceviriyordu - bu iş bu (guclu, yazilim GPU'lu) sunucuda
        # hizli olsa da GERCEK bir telefonda (ozellikle ilk acilista, font
        # glyph onbellegi bosken) fark edilir bir sure surebilir. O sure
        # boyunca ekrana HICBIR SEY cizilmiyordu (popup'in kendisi de dahil) -
        # kullaniciya "dokunma algilanmadi, uygulama dondu" hissi veren tam
        # olarak buydu.
        #
        # DUZELTME: Once popup'i (baslik + bos/"Yükleniyor" govde ile) HEMEN
        # aciyoruz - bu, dokunmanin algilandigini ANINDA gosteriyor. Asil agir
        # is (217 butonun olusturulmasi) bir sonraki Clock karesine
        # devrediliyor - boylece popup'in kendi acilis cizimi ekrana yansidiktan
        # SONRA buton listesi kuruluyor, "donma" hissi ortadan kalkiyor
        # (toplam sure ayni ama kullanici artik bir tepki GORUYOR).
        #
        # NOT (klavye): Hareket kutuphanesi 217 hareme cikinca elle arama
        # pratik hale geldi. Bu TextInput, uygulamada bilincli olarak geri
        # getirilen TEK klavye kullanan yer - kalan her yerde (Set/Tekrar/
        # Agirlik/RIR/Dinlenme vb.) hala +/- stepper var, klavye hic acilmiyor.
        # Eger bu arama kutusu eskisi gibi donmaya sebep olursa, geri almak
        # kolay: sadece bu fonksiyonu (ve search TextInput'i) eski, arama
        # kutusu olmayan haline dondurmek yeterli - baska hicbir ekran
        # etkilenmiyor.
        app = App.get_running_app()
        content = BoxLayout(orientation="vertical", spacing=dp(6), padding=dp(10))
        loading_lbl = label("Yükleniyor…", color=MUTED, halign="center", height=dp(200))
        content.add_widget(loading_lbl)
        popup = Popup(title=title, size_hint=(0.9, 0.9), content=content)
        # animation=False: bu popup'in acilisi ONCEDEN animasyonluydu (tek
        # istisna - dosyadaki BASKA HICBIR popup.open() cagrisinda animasyon
        # yok). Kullanicinin gonderdigi ekran goruntusunde (Bench Dip) eski
        # Hedef popup'inin kalintisinin gorunmesi, tam olarak "‹ Geri" ->
        # do_back() -> BU popup'i acan open_exercise_picker() akisinda
        # oluyordu - do_back() onceki Hedef popup'ini animasyonsuz kapatiyor
        # ama BU popup fade-in ile aciliyordu, o solma suresi boyunca eski
        # icerigin kalintisi gorunebiliyordu. Diger butun popup.open()
        # cagrilariyla tutarli olmasi icin burada da kapatiyoruz.
        popup.open(animation=False)

        def build_body(*_a):
            content.clear_widgets()

            # Klavye HENUZ acilmadan once pencerenin "tam" (kucultulmemis)
            # yuksekligini referans olarak saklıyoruz - asagidaki pick()
            # icinde klavyenin GERCEKTEN kapanip kapanmadigini (sabit bir
            # sure tahmin etmek yerine) buna gore anliyoruz.
            full_window_height = Window.height

            # NOT (Geri butonu tasindi): burada ayri bir "‹ Geri" butonu
            # ARTIK YOK - kullanici geri bildirimiyle bunun "yanlis yerde"
            # oldugunu, asil ihtiyacin bir hareket SECTIKTEN SONRA (Hedef
            # ekraninda) "vazgecip baska hareket seçeyim" durumunda oldugunu
            # belirtti. Bkz. open_target_editor()'daki on_back parametresi.
            # Bu listeyi hicbir sey secmeden kapatmak icin popup'in disina
            # dokunmak yeterli (Popup varsayilani auto_dismiss=True).
            header = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(6))
            # UX incelemesi (Task: Hareketler ekranina da arama eklendi) -
            # bu TextInput artik shared.exercise_search_input() FABRIKASI
            # uzerinden kuruluyor (bkz. o fonksiyondaki KOK NEDEN notu) -
            # gorunum/davranis BIREBIR AYNI kaldi, sadece tanim tekilleşti.
            search = exercise_search_input()
            header.add_widget(search)
            content.add_widget(header)

            names_sorted = sorted(core.all_exercise_names(app.state))

            # Task 17 (217 elemanli listede performans - "sadece gorunen
            # satirlar somutlastirilsin"): eskiden burada arama/filtre HER
            # degistiginde eslesen HER hareket icin ayri bir Button nesnesi
            # olusturuluyordu (yukaridaki fonksiyon-basi KOK NEDEN notundaki
            # "donma hissi" ile ayni kok sebep - sadece ilk acilista degil,
            # HER tus vurusunda tekrarlaniyordu). RecycleView'e gecildi:
            # _PickerRow'un SINIRLI sayida (sadece ekranda gorunen + kucuk
            # bir tampon kadar) ornegi olusturulup kaydirma sirasinda AYNI
            # orneklar YENIDEN KULLANILIR - artik arama kutusuna her harf
            # yazildiginda 217 degil, sadece rv.data (hafif dict listesi)
            # degisiyor; gercek Button widget'lari sadece kaydirilarak
            # GORUNUR hale geldikce kurulur. Davranis (arama-yaz-filtrele,
            # dokunup-sec, bos sonuc mesaji) BIREBIR AYNI kaldi.
            # KOK NEDEN (kullanicidan gelen gercek hata - "Hareketlerin
            # hiçbiri yok", Hareket Seç popup'i tamamen bos aciliyordu):
            # rv.viewclass, Kivy'de bir AliasProperty - SETTER'i
            # "self.layout_manager varsa ONA ata, yoksa hicbir sey yapma"
            # seklinde calisiyor (bkz. kivy/uix/recycleview/__init__.py
            # RecycleView._set_viewclass). rv.add_widget(rv_layout)
            # CAGRILMADAN ONCE rv.layout_manager HENUZ YOK (RecycleView,
            # layout_manager'i SADECE kendisine bir RecycleLayoutManagerBehavior
            # COCUGU EKLENINCE otomatik atar). Yani "rv.viewclass = _PickerRow"
            # SATIRI, rv_layout EKLENMEDEN once cagrilirsa SESSIZCE HICBIR
            # SEY YAPMAZ - hata da vermez, sadece viewclass hep None kalir,
            # RecycleDataAdapter hicbir gercek satir widget'i olusturamaz
            # (rv.data dolu olsa, minimum_height/scrollbar dogru hesaplansa
            # BILE - tam ekranda gordugumuz: arama kutusu var, altinda BOS,
            # ince bir kaydirma cubugu var ama hic satir yok). Bu, GERCEK
            # cihazda VE bu depodaki xvfb tabanli duman testinde AYNI sekilde
            # tekrarlanan, ortam-bagimsiz gercek bir sira/mantik hatasiydi -
            # daha once (yanlislikla) "RecycleView headless ortamda gercek
            # widget kurmuyor" diye test-ortami sinirlamasi sanilmisti; asil
            # sebep BUYMUS.
            #
            # DUZELTME: rv.viewclass ATANMASI, rv.add_widget(rv_layout)
            # CAGRISINDAN SONRAYA tasindi - artik layout_manager zaten
            # atanmisken viewclass gercekten layout_manager'a gecebiliyor.
            rv = RecycleView(size_hint=(1, 1))
            rv_layout = RecycleBoxLayout(
                orientation="vertical", size_hint_y=None, spacing=dp(4),
                default_size=(None, dp(38)), default_size_hint=(1, None),
            )
            rv_layout.bind(minimum_height=rv_layout.setter("height"))
            rv.add_widget(rv_layout)
            rv.viewclass = _PickerRow

            empty_lbl = label("Sonuç bulunamadı.", color=MUTED, halign="center", height=dp(60))

            def refresh(query):
                q = query.strip().lower()
                matches = [n for n in names_sorted if q in n.lower()] if q else names_sorted
                if not matches:
                    # bos sonuc: listeyi (rv) kaldirip mesaji goster - eski
                    # kodda ayni gorsel sonuc col.add_widget(empty_lbl) ile
                    # elde ediliyordu.
                    if rv.parent is content:
                        content.remove_widget(rv)
                    if empty_lbl.parent is None:
                        content.add_widget(empty_lbl)
                    return
                if empty_lbl.parent is content:
                    content.remove_widget(empty_lbl)
                if rv.parent is None:
                    content.add_widget(rv)

                def make_pick(name):
                    # KOK NEDEN NOTU: bu fabrika fonksiyonu, eski koddaki
                    # "def pick(*_a, name=n):" varsayilan-parametre hilesinin
                    # (dongudeki gec-baglanma/late-binding tuzagini onlemek
                    # icin) RecycleView data-listesi bağlaminda karsiligidir -
                    # her make_pick(n) cagrisi KENDI izole "name" degiskenine
                    # sahip yeni bir pick() dondurur, tipki eskisi gibi HER
                    # satirin DOGRU hareket adiyla eslesmesini garanti eder.
                    def pick():
                        # KOK NEDEN 1 (dogrudan tiklamada da olan eski kayma):
                        # normal (animasyonlu) dismiss ~0.25sn boyunca solarak
                        # kapanir - bu sure icinde on_pick(name) HEMEN yeni bir
                        # popup (Hedef) actigi icin iki popup ayni anda yari
                        # saydam ust uste biniyordu. Aninda (animasyonsuz)
                        # kapatarak bunu cozduk.
                        #
                        # KOK NEDEN 2 (SADECE arama kutusu kullanildiginda
                        # devam eden kayma): arama kutusuna dokunulunca Android
                        # klavyeyi acar ve pencereyi kucultur (adjustResize).
                        # Sonuca dokununca klavye ODAK KAYBEDINCE kapanmaya
                        # BASLAR ama bu KAPANMA/yeniden-buyume ANLIK degil -
                        # Android'in kendi (cihazdan cihaza degisen suredeki)
                        # kapanma animasyonu var. O animasyon bitmeden Hedef
                        # popup'ini acip fit_popup_to_content() ile boyutunu
                        # HESAPLARSAK, hesaplama HALA kucuk (klavye acikken
                        # kucultulmus) pencereye gore yapiliyor.
                        #
                        # ONCEKI DUZELTME (sabit 0.3sn bekleme) YETERSIZ
                        # CIKTI - kullanici ayni kaymayi tekrar bildirdi.
                        # Sabit bir sure TAHMIN ETMEK yerine, pencerenin
                        # GERCEKTEN eski (klavyesiz) yuksekligine donmesini
                        # Window.on_resize event'i ile BEKLIYORUZ - boylece
                        # cihaz ne kadar yavas/hizli olursa olsun doğru
                        # anda aciliyoruz. Resize event hic gelmezse (bazi
                        # cihaz/durumlarda olabilir) 1.5sn'lik bir guvenlik
                        # agi var, sonsuza kadar beklemeyelim diye.
                        # KOK NEDEN 3 (kullanici bildirimiyle bulundu - "her
                        # cihazda, her zaman SADECE bu ekranda" - yani rastgele
                        # bir GPU/zamanlama sorunu DEGIL, deterministik bir
                        # sıralama hatasi): Bu picker popup'ini dismiss()
                        # ettikten HEMEN sonra, AYNI Python cagrisi icinde
                        # (hicbir Kivy karesi/cizimi araya girmeden) Hedef
                        # popup'ini acmak (on_pick -> open_target_editor ->
                        # yeni Popup + fit_popup_to_content + popup.open),
                        # Kivy'e "once eskisini tamamen kaldir, SONRA
                        # yenisini ciz" diyecek bir kare sinirini hic
                        # yasatmiyordu. Sonuc: eskisinin canvas/arka plan
                        # kalintisi, yenisinin arkasinda/icinde gorunebiliyordu
                        # - btun cihazlarda ayni sekilde, cunku bu bir donanim
                        # rastgeleligi degil, kod sirasi meselesi. Aralarina
                        # Clock.schedule_once(..., 0) ile TAM BIR KARE
                        # sinirini bilerek sokuyoruz: dismiss() bir sonraki
                        # karede tamamen islensin, Hedef popup'i ONDAN
                        # SONRAKI karede acilsin.
                        def open_next(*_c, _name=name):
                            on_pick(_name)

                        had_focus = search.focus
                        search.focus = False
                        popup.dismiss(animation=False)

                        if not had_focus or Window.height >= full_window_height - dp(2):
                            # Klavye hic acilmadiysa (dogrudan listeden secim)
                            # VEYA pencere zaten tam yuksekligindeyse (klavye
                            # zaten kapanmis) ekstra bekleme yok - ama yine de
                            # bir kare sinirini (yukaridaki not) bilerek
                            # birakiyoruz.
                            Clock.schedule_once(open_next, 0)
                            return

                        state = {"done": False}

                        def proceed(*_b):
                            if state["done"]:
                                return
                            state["done"] = True
                            Window.unbind(on_resize=on_resize_cb)
                            Clock.schedule_once(open_next, 0)

                        def on_resize_cb(*_b):
                            if Window.height >= full_window_height - dp(2):
                                proceed()

                        Window.bind(on_resize=on_resize_cb)
                        Clock.schedule_once(proceed, 1.5)  # guvenlik agi

                    return pick

                rv.data = [{"text": n, "on_release": make_pick(n)} for n in matches]

            search.bind(text=lambda _w, val: refresh(val))
            refresh("")
            # NOT: serbest metinle "yeni hareket adi" ekleme HALA yok -
            # arama sadece kutuphanedeki 217 onceden tanimli hareketi
            # filtreliyor, olmayan bir ismi yazip "ekle" diye bir yol yok.

        Clock.schedule_once(build_body, 0)
        return popup

    def open_exercise_picker(self, day_id):
        def on_pick(name):
            # on_back: kullanici Hedef ekranindayken "‹ Geri"ye basarsa,
            # tekrar hareket arama/secme listesine donsun (baska bir
            # hareket secebilsin) - bkz. open_target_editor()'daki not.
            def on_back():
                self.open_exercise_picker(day_id)
            self.open_target_editor({"id": day_id}, name, on_back=on_back)
        self._build_exercise_picker("Hareket Seç", on_pick)

    def open_target_editor(self, day, name, on_back=None):
        # Bu popup'taki alanlar (Set/Tekrar min/Tekrar max/Agirlik/RIR/
        # Dinlenme) klavye kullanmiyor - bkz. make_stepper() tanimindaki not.
        #
        # on_back (kullanici bildirimiyle eklendi - "Geri" butonu ONCEDEN
        # hareket arama listesinde idi, kullanici bunun "yanlis yerde"
        # oldugunu, asil ihtiyacin bir hareket SECTIKTEN SONRA "vazgecip
        # baska hareket seçeyim" durumunda oldugunu belirtti): SADECE
        # day_card()'daki "+ Hareket" -> secim akisindan (open_exercise_picker
        # uzerinden) gelindiginde doludur - o zaman "‹ Geri" gorunur ve
        # tekrar hareket listesini acar. Gundeki VAROLAN bir harekete
        # dokunup (day_card icindeki row.on_release) hedefini duzenlerken
        # None kalir - donulecek bir "onceki liste ekrani" olmadigi icin
        # orada "‹ Geri" hic gosterilmez.
        app = App.get_running_app()
        state = app.state
        day_obj = next((d for d in state["program"]["days"] if d["id"] == day["id"]), None)
        existing = next((e for e in day_obj["exercises"] if e["name"] == name), {}) if day_obj else {}

        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10), size_hint_y=None)
        content.bind(minimum_height=content.setter("height"))

        title_row = BoxLayout(size_hint_y=None, height=dp(32), spacing=dp(8))
        content.add_widget(title_row)

        sets_i = make_stepper("Set", existing.get("targetSets"), step=1)
        rmin_i = make_stepper("Tekrar min", existing.get("targetRepsMin"), step=1)
        rmax_i = make_stepper("Tekrar max", existing.get("targetRepsMax"), step=1)
        # targetWeight depoda HER ZAMAN kg - kullaniciya kendi sectigi birimde
        # gosteriyoruz, kaydederken (asagida do_save icinde) tekrar kg'ye ceviriyoruz.
        w_step = 2.5 if weight_unit() == "kg" else 5
        w_i = make_stepper(f"Ağırlık ({weight_unit()})", round_display_weight(to_display_weight(existing.get("targetWeight"))),
                            step=w_step, decimals=True)
        step_c = make_increment_chooser(state, name)
        rest_i = make_stepper("Dinlenme (sn)", existing.get("restSeconds"), step=15)
        # KOK NEDEN (detayli incelemede bulundu): 6 stepper + not alani ~610dp,
        # telefon penceresinde (ozellikle not klavyesi acikken) popup'in
        # alabilecegi yuksekligi asiyor, baslik/Geri/Kaydet kirpiliyordu.
        # DUZELTME: stepper'lar kaydirilabilir bir govdede; baslik satiri ve
        # Kaydet butonu sabit kaliyor, govde mevcut yukseklige gore kisaliyor.
        inner = BoxLayout(orientation="vertical", spacing=dp(8), size_hint_y=None)
        inner.bind(minimum_height=inner.setter("height"))
        body = ScrollView(size_hint_y=None, do_scroll_x=False, bar_width=dp(3))
        body.add_widget(inner)
        content.add_widget(body)
        # Iki kademe: once temel alanlar (set, tekrar araligi, agirlik); "Diger
        # ayarlar" acilinca artis adimi, dinlenme ve not.
        for w in (sets_i, rmin_i, rmax_i, w_i):
            inner.add_widget(w)
        extra = BoxLayout(orientation="vertical", spacing=dp(8), size_hint_y=None)
        extra.bind(minimum_height=extra.setter("height"))
        extra.add_widget(step_c)
        extra.add_widget(rest_i)
        extra.add_widget(label("Not", size=12, color=MUTED, height=dp(16)))
        note_i = note_input(text=existing.get("note") or "")
        extra.add_widget(note_i)
        more_btn = styled_button("Diğer ayarlar", color=RAISED, text_color=MUTED, height=dp(38))
        inner.add_widget(more_btn)

        def toggle_more(*_a, force=None):
            show = (extra.parent is None) if force is None else force
            if show and extra.parent is None:
                inner.add_widget(extra)
                more_btn.text = "DİĞER AYARLARI GİZLE"
            elif not show and extra.parent is not None:
                inner.remove_widget(extra)
                more_btn.text = "DİĞER AYARLAR"
        more_btn.bind(on_release=toggle_more)
        if existing.get("note") or existing.get("restSeconds") or core.custom_increment_step(name, state):
            toggle_more(force=True)
        self._target_toggle_more = toggle_more

        # KOK NEDEN (kullanicinin gonderdigi ekran goruntusunde "‹ Geri"
        # kutusu duzgun ama hemen yanindaki hareket adi ve altindaki alanlar
        # arka plansiz gorunup arkadaki gun kartinin satiri sizmasi): Popup
        # ONCEDEN yari-dolu bir content ile OLUSTURULUYOR, SONRA title_row'a
        # (geri butonu + isim) ve content'e (Kaydet butonu) daha fazla widget
        # EKLENIYORDU. Popup'in kendi arka plan/boyut hesaplamasi
        # (fit_popup_to_content -> content.bind(minimum_height=...)) her
        # ekleme ile TEKRAR TEKRAR tetikleniyordu - Popup zaten ACILMIS
        # (veya acilmaya hazirlanirken) boyle asamali buyumeler, gercek
        # cihazda Popup'in kendi arka plan dikdortgeninin YENI icerigin
        # tamamini henuz kapsamadigi bir ara kareyi GORUNUR kilabiliyordu.
        # DUZELTME: content'i (title_row'un TAM icerigi + tum steplar + Kaydet
        # butonu dahil) TAMAMEN bitirdikten SONRA Popup'i olusturup boyutunu
        # TEK SEFERDE hesapliyoruz - Popup hic yari-dolu bir content ile var
        # olmuyor.
        if on_back is not None:
            def do_back(*_a):
                # KOK NEDEN (kullanicinin "Bench Dip" ekran goruntusunde
                # gorulen, eski Hedef popup'inin kalintisinin yeni popup'in
                # arkasinda gorunmesi): "hareket sec -> Hedef" yonunu daha
                # once duzelttik (bkz. pick() icindeki KOK NEDEN 3 notu -
                # dismiss() ile bir sonraki popup.open() arasina bilerek bir
                # Clock karesi koyduk) AMA "‹ Geri" ile TERS yonde (Hedef'ten
                # cikip tekrar hareket listesini acarken) ayni duzeltmeyi
                # UNUTMUSTUK - burada da dismiss() hemen ardindan (ayni Python
                # cagrisinda) on_back() -> open_exercise_picker() -> yeni bir
                # Popup aciliyordu. Ayni sekilde bir kare araya koyuyoruz.
                note_i.focus = False
                popup.dismiss(animation=False)
                Clock.schedule_once(lambda *_b: on_back(), 0)
            back_btn = styled_button("‹ Geri", color=RAISED, text_color=TEXT,
                                      size_hint=(None, None), size=(dp(84), dp(32)))
            back_btn.bind(on_release=do_back)
            title_row.add_widget(back_btn)
        title_row.add_widget(label(name, size=17, bold=True, height=dp(28)))

        save_btn = styled_button("Kaydet")

        def to_num(value, cast=int):
            if value is None:
                return None
            return cast(value)

        def do_save(*_):
            if rmin_i.value and rmax_i.value and rmin_i.value > rmax_i.value:
                toast(app, "Tekrar min, tekrar max'tan büyük olamaz")
                return
            core.set_day_exercise_target(
                state, day["id"], name,
                target_sets=to_num(sets_i.value), target_reps_min=to_num(rmin_i.value),
                target_reps_max=to_num(rmax_i.value),
                target_weight=to_storage_kg(to_num(w_i.value, float)),
                target_rir=existing.get("targetRIR"), rest_seconds=to_num(rest_i.value),
                note=note_i.text.strip(),
            )
            core.set_increment_step(state, name, step_c.value)
            app.save()
            # search.focus = False (bkz. _build_exercise_picker'daki pick()
            # icindeki AYNI desen) - not alaninda hala odak/klavye acikken
            # dismiss edersek, klavye kapanma animasyonu popup kapandiktan
            # SONRA da bir sure devam edebilir; once odaktan cikariyoruz.
            note_i.focus = False
            # animation=False: diger tum popup gecislerinde oldugu gibi (bkz.
            # _build_exercise_picker'daki notlar) - kullanici hemen ardindan
            # baska bir hareketin hedefini acarsa, eski (hala solmakta olan)
            # Hedef popup'i ile yenisi ust uste binmesin.
            popup.dismiss(animation=False)
            self.render(keep_scroll=True)

        save_btn.bind(on_release=do_save)
        content.add_widget(save_btn)
        # content ARTIK TAMAMEN HAZIR (title_row + 6 stepper + Kaydet) -
        # Popup'i ve boyutunu SIMDI, TEK SEFERDE olusturuyoruz.
        popup = Popup(title="Hedef", content=content, size_hint=(0.9, None))
        from kivy.core.window import Window as _Win

        def fit_body(*_):
            # popup'in alabilecegi toplam yukseklikten sabit parcalari
            # (popup basligi/kenarliklar payi, baslik satiri, Kaydet, bosluklar)
            # cikarip kalani govdeye ver.
            fixed = dp(72) + title_row.height + save_btn.height + dp(10) * 2 + dp(8) * 2
            avail = _Win.height * 0.9 - fixed
            body.height = max(dp(120), min(inner.height, avail))

        def unbind_fit_body(*_):
            _Win.unbind(size=fit_body)
        inner.bind(height=fit_body)
        _Win.bind(size=fit_body)
        popup.bind(on_dismiss=unbind_fit_body)
        fit_body()
        fit_popup_to_content(popup, content)
        # animation=False: Popup.open() de VARSAYILAN olarak solarak
        # (alpha 0->1) acilir - bu popup ozellikle arama+klavye akisindan
        # (yukaridaki Window.on_resize bekleyisinden) HEMEN sonra acildigi
        # icin, ayni anda hem pencere yeniden duzeni hem de bu fade-in
        # animasyonu calisirsa cihazda ekstra agir/tutarsiz bir kare
        # olusabilir - bildirilen kaymanin bir parcasi bu da olabilir.
        # Aninda (solmadan) acarak bu ihtimali de ortadan kaldiriyoruz.
        popup.open(animation=False)

    # ---- Aktif antrenman ----
    def _plan(self):
        try:
            if self.manager is not None and self.manager.has_screen("plan"):
                return self.manager.get_screen("plan")
        except Exception:
            pass
        return None

    def start_session(self, day_id, is_deload=False):
        app = App.get_running_app()
        core.start_session(app.state, day_id, is_deload)
        app.save()
        if self.manager is not None and self.manager.current != "program":
            self.manager.current = "program"
        self.render()

    # ------------------------------------------------------------------
    # Bugun (antrenman yokken ana ekran)
    # ------------------------------------------------------------------
    def render_today(self, state):
        scroll = ScrollView()
        col = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(12),
                        padding=[dp(16), dp(14), dp(16), dp(24)])
        col.bind(minimum_height=col.setter("height"))
        now = datetime.now()
        col.add_widget(label(f"{TR_DAYS[now.weekday()]}, {now.day} {TR_MONTHS[now.month - 1]}",
                             size=13.5, color=MUTED, height=dp(18)))
        col.add_widget(heading("Bugün", size=32, height=dp(46)))

        prog = state["program"]
        next_id = core.next_suggested_day_id(state)
        day = next((d for d in prog["days"] if d["id"] == next_id), None)
        hero = Card(size_hint_y=None)
        hero.spacing = dp(4)
        hero.bind(minimum_height=hero.setter("height"))
        bg_rect(hero, ACCENT_SOFT, radius=dp(20))
        if day is not None:
            top = BoxLayout(size_hint_y=None, height=dp(28))
            wrap = BoxLayout(size_hint=(None, None), size=(dp(156), dp(28)))
            wrap.add_widget(chip("Sıradaki antrenman", bg=CARD, width=dp(156), height=dp(26)))
            top.add_widget(wrap)
            top.add_widget(label(prog.get("name") or "", size=12.5, color=MUTED, halign="right", height=dp(28)))
            hero.add_widget(top)
            hero.add_widget(heading(day["name"], size=27, height=dp(42)))
            hero.add_widget(label(f"{len(day['exercises'])} hareket", size=13.5, color=MUTED, height=dp(18)))
            hero.add_widget(Widget(size_hint_y=None, height=dp(6)))
            for ex in day["exercises"][:7]:
                row = BoxLayout(size_hint_y=None, height=dp(26), spacing=dp(6))
                row.add_widget(label(ex["name"], size=14.5, height=dp(22)))
                tgt = target_label(ex)
                sug = core.suggested_weight_for(state, ex["name"], ex.get("targetRepsMin"),
                                                ex.get("targetRepsMax"), ex.get("targetSets"))
                right = tgt
                color = MUTED
                if sug:
                    w_txt = fmt_weight(sug["weight"])
                    if sug["reason"] == "ceiling":
                        right = f"{tgt} · {w_txt} ↑" if tgt else f"{w_txt} ↑"
                        color = ACCENT
                    else:
                        right = f"{tgt} · {w_txt}" if tgt else w_txt
                row.add_widget(mono_label(right, size=13, color=color, halign="right",
                                          size_hint_x=None, width=dp(170), height=dp(22)))
                hero.add_widget(row)
            if len(day["exercises"]) > 7:
                hero.add_widget(label(f"+{len(day['exercises']) - 7} hareket daha", size=12.5, color=FAINT, height=dp(18)))
            hero.add_widget(Widget(size_hint_y=None, height=dp(8)))
            start = styled_button("Antrenmanı başlat", height=dp(52))
            start.bind(on_release=lambda *_: self.start_session(day["id"]))
            hero.add_widget(start)
            other = Button(text="Başka bir gün seç", size_hint_y=None, height=dp(36),
                           background_color=TRANSPARENT, color=MUTED, font_size=sp_(13.5))
            other.bind(on_release=lambda *_: setattr(self.manager, "current", "plan"))
            hero.add_widget(other)
        else:
            hero.add_widget(heading("Programını oluştur", size=24, height=dp(36)))
            hero.add_widget(label("Hedefini ve haftada kaç gün çalışacağını seç; günler hazır hareketlerle "
                                  "dolsun. İstediğini sonra değiştirirsin.", size=13.5, color=MUTED))
            mk = styled_button("Program oluştur", height=dp(50))
            mk.bind(on_release=lambda *_: self._open_wizard())
            hero.add_widget(mk)
        self._today_hero = hero
        col.add_widget(hero)

        # Sonraki antrenmanlar: bir haftalik plan (siradaki gun hero'da)
        self._upcoming = core.upcoming_workouts(state) if day is not None else []
        self._upcoming_rows = []
        if len(self._upcoming) > 1:
            col.add_widget(label("SONRAKİ ANTRENMANLAR", size=12, bold=True, color=FAINT, height=dp(22)))
            box = Card(size_hint_y=None)
            box.padding = (dp(6), dp(6))
            box.spacing = dp(2)
            box.bind(minimum_height=box.setter("height"))
            for item in self._upcoming[1:]:
                box.add_widget(self._upcoming_row(item))
            hint = label("Dokun: her harekette ne önereceğini önceden gör", size=12, color=FAINT,
                         padding=(dp(10), 0))
            box.add_widget(hint)
            col.add_widget(box)

        # Bu hafta
        col.add_widget(label("BU HAFTA", size=12, bold=True, color=FAINT, height=dp(22)))
        week = Card(size_hint_y=None)
        week.spacing = dp(10)
        week.bind(minimum_height=week.setter("height"))
        cur_key = core.period_key(core.now_ms(), "week")
        week_sessions = [s for s in state["history"] if core.period_key(s["startedAt"], "week") == cur_key]
        done_days = {datetime.fromtimestamp(s["startedAt"] / 1000).weekday() for s in week_sessions}
        target = int(prog.get("daysPerWeek") or max(1, len(prog["days"])) or 3)
        ton = sum(core.session_tonnage(s) for s in week_sessions)
        wtop = BoxLayout(size_hint_y=None, height=dp(26))
        wtop.add_widget(label(f"{len(week_sessions)} / {target} antrenman", size=16, bold=True, height=dp(24)))
        wtop.add_widget(mono_label(fmt_weight(ton), size=13, color=MUTED, halign="right", height=dp(24)))
        week.add_widget(wtop)
        strip = BoxLayout(size_hint_y=None, height=dp(38), spacing=dp(5))
        for i, dname in enumerate(("Pt", "Sa", "Ça", "Pe", "Cu", "Ct", "Pz")):
            done = i in done_days
            is_today = i == now.weekday()
            cell = Label(text=dname, font_name="Roboto", bold=True, font_size=sp_(12.5),
                         color=ACCENT_DARK if done else (TEXT if is_today else MUTED))
            bg_rect(cell, ACCENT if done else (CARD if is_today else RAISED), radius=dp(10))
            if is_today and not done:
                with cell.canvas.before:
                    Color(*ACCENT)
                    ln = Line(rounded_rectangle=(0, 0, 10, 10, dp(10)), width=1.2)
                cell.bind(pos=lambda w, *_a, ln=ln: setattr(ln, "rounded_rectangle", (w.x + 1, w.y + 1, w.width - 2, w.height - 2, dp(10))),
                          size=lambda w, *_a, ln=ln: setattr(ln, "rounded_rectangle", (w.x + 1, w.y + 1, w.width - 2, w.height - 2, dp(10))))
            strip.add_widget(cell)
        week.add_widget(strip)
        self._week_card = week
        col.add_widget(week)

        advice = core.deload_advice(state)
        if advice["recommend"]:
            col.add_widget(self._build_deload_strip(advice))

        prs = core.recent_prs(state, limit=1)
        if prs and core.now_ms() - prs[0]["date"] < 14 * 86400000:
            pr = prs[0]
            when = datetime.fromtimestamp(pr["date"] / 1000)
            row = ClickableRow(size_hint_y=None, height=dp(58), spacing=dp(10), padding=(dp(14), dp(10)))
            bg_rect(row, CARD, radius=dp(14))
            txt = BoxLayout(orientation="vertical")
            txt.add_widget(label("Yeni rekor", size=14.5, bold=True, height=dp(20)))
            txt.add_widget(label(f"{pr['name']} {fmt_weight(pr['weight'])} · {TR_DAYS[when.weekday()]}",
                                 size=12.5, color=MUTED, height=dp(18)))
            row.add_widget(txt)
            row.add_widget(LineIcon(kind="chevron", color=list(FAINT), size_hint=(None, None), size=(dp(20), dp(38))))
            row.bind(on_release=lambda *_: setattr(self.manager, "current", "report"))
            col.add_widget(row)

        free = styled_button("Serbest antrenman", color=RAISED, text_color=TEXT)
        free.bind(on_release=lambda *_: self.start_session(None))
        col.add_widget(free)
        scroll.add_widget(col)
        return scroll

    # ------------------------------------------------------------------
    # Gelecek antrenman onizlemesi
    # ------------------------------------------------------------------
    @staticmethod
    def _upcoming_summary(item):
        parts = [f"{len(item['exercises'])} hareket"]
        if item["up"]:
            parts.append(f"{item['up']} artış")
        if item["down"]:
            parts.append(f"{item['down']} hafifle")
        if not item["up"] and not item["down"]:
            parts.append("ağırlıklar aynı" if len(item["exercises"]) > item["new"] else "ilk kez")
        return " · ".join(parts)

    def _upcoming_row(self, item):
        row = ClickableRow(size_hint_y=None, height=dp(58), spacing=dp(10), padding=(dp(8), dp(8)))
        row.upcoming_order = item["order"]
        num = Label(text=str(item["order"]), font_name="Roboto", bold=True, font_size=sp_(13),
                    color=MUTED, size_hint=(None, None), size=(dp(30), dp(30)))
        bg_rect(num, RAISED, radius=dp(15))
        nw = BoxLayout(size_hint_x=None, width=dp(30), padding=(0, dp(6)))
        nw.add_widget(num)
        row.add_widget(nw)
        txt = BoxLayout(orientation="vertical")
        txt.add_widget(label(item["day"]["name"], size=15, bold=True, height=dp(21)))
        txt.add_widget(label(self._upcoming_summary(item), size=12.5,
                             color=ACCENT if item["up"] else MUTED, height=dp(18)))
        row.add_widget(txt)
        row.add_widget(LineIcon(kind="chevron", color=list(FAINT), size_hint=(None, None), size=(dp(20), dp(42))))
        row.bind(on_release=lambda *_a, o=item["order"]: self.open_upcoming(o))
        self._upcoming_rows.append(row)
        return row

    def open_upcoming(self, order=1):
        """Siradaki antrenmanlardan birinin onizlemesi: her harekette hedef,
        onerilen agirlik (son agirliktan farki), etiket ve nedeni. Onceki /
        sonraki ile hafta icinde gezilir; "Başlat" o gunu baslatir."""
        app = App.get_running_app()
        state = app.state
        items = core.upcoming_workouts(state)
        if not items:
            return None
        pos = {"i": max(0, min(len(items) - 1, order - 1))}
        outer = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(12), size_hint_y=None)
        outer.bind(minimum_height=outer.setter("height"))
        head = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(2))
        head.bind(minimum_height=head.setter("height"))
        outer.add_widget(head)
        scroll = ScrollView(size_hint_y=None, do_scroll_x=False)
        inner = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(8))
        inner.bind(minimum_height=inner.setter("height"))
        scroll.add_widget(inner)

        def fit_scroll(*_a):
            scroll.height = min(inner.height, Window.height * 0.52)
        inner.bind(height=fit_scroll)
        outer.add_widget(scroll)
        note = label("Öneriler bugüne kadarki kayıtlarına göre. Aradaki antrenmanların sonucu "
                     "bunları değiştirebilir; asıl öneri antrenmanı başlattığında hesaplanır.",
                     size=11.5, color=FAINT)
        outer.add_widget(note)
        nav = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        prev_b = styled_button("‹", color=RAISED, text_color=TEXT, size_hint_x=None, width=dp(52))
        next_b = styled_button("›", color=RAISED, text_color=TEXT, size_hint_x=None, width=dp(52))
        start_b = styled_button("Başlat")
        nav.add_widget(prev_b); nav.add_widget(start_b); nav.add_widget(next_b)
        outer.add_widget(nav)
        close_b = styled_button("Kapat", color=RAISED, text_color=TEXT)
        outer.add_widget(close_b)
        popup = Popup(title="Önizleme", content=outer, size_hint=(0.94, None))
        advice = core.deload_advice(state)

        def draw():
            item = items[pos["i"]]
            popup.title = f"{item['order']}. antrenman · {item['day']['name']}"
            head.clear_widgets()
            sub = "Sıradaki antrenman" if item["order"] == 1 else f"Sıradakinden {item['order'] - 1} sonra"
            head.add_widget(label(f"{sub} · {self._upcoming_summary(item)}", size=12.5, color=MUTED))
            if item["repeat"]:
                head.add_widget(label("Bu gün haftada ikinci kez geliyor: ilkinin sonucuna göre öneri değişecek.",
                                      size=12, color=FAINT))
            if advice.get("recommend"):
                head.add_widget(label("Deload zamanı: bu haftayı hafif geçmek için günü Program'dan "
                                      "\"Deload\" ile başlatabilirsin.", size=12, color=ACCENT))
            inner.clear_widgets()
            for ex in item["exercises"]:
                inner.add_widget(self._upcoming_exercise_block(state, ex))
            if not item["exercises"]:
                inner.add_widget(label("Bu güne henüz hareket eklenmemiş.", size=13, color=MUTED))
            fit_scroll()
            scroll.scroll_y = 1
            prev_b.disabled = pos["i"] == 0
            next_b.disabled = pos["i"] >= len(items) - 1
            prev_b.opacity = 0.35 if prev_b.disabled else 1
            next_b.opacity = 0.35 if next_b.disabled else 1
            Clock.schedule_once(lambda *_a: fit_popup_to_content(popup, outer), 0)

        def move(delta):
            pos["i"] = max(0, min(len(items) - 1, pos["i"] + delta))
            draw()

        def start(*_a):
            popup.dismiss(animation=False)
            self.start_session(items[pos["i"]]["day"]["id"])

        prev_b.bind(on_release=lambda *_a: move(-1))
        next_b.bind(on_release=lambda *_a: move(1))
        start_b.bind(on_release=start)
        close_b.bind(on_release=lambda *_a: popup.dismiss(animation=False))
        draw()
        fit_popup_to_content(popup, outer)
        popup.open(animation=False)
        self._upcoming_popup = {"popup": popup, "move": move, "pos": pos, "items": items}
        return popup

    @staticmethod
    def _upcoming_exercise_block(state, ex):
        sug = ex["suggestion"]
        tgt = target_label(ex["target"])
        blk = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(3), padding=(dp(12), dp(10)))
        blk.bind(minimum_height=blk.setter("height"))
        bg_rect(blk, CARD, radius=dp(14))
        blk.upcoming_name = ex["name"]
        top = BoxLayout(size_hint_y=None, spacing=dp(6))
        name_l = label(ex["name"], size=14.5, bold=True)
        top.add_widget(name_l)
        if sug is None:
            right, color = "—", FAINT
        else:
            recs = core._exercise_records(state, ex["name"])
            last_w = recs[0]["weight"] if recs else sug["weight"]
            if sug["weight"] <= 0 and last_w <= 0:
                right = "vücut ağırlığı"
            elif abs(last_w - sug["weight"]) > 1e-9:
                right = f"{fmt_weight(last_w)} → {fmt_weight(sug['weight'])}"
            else:
                right = fmt_weight(sug["weight"])
            color = ACCENT if ex["trend"] == "up" else (STEEL if ex["trend"] == "down" else TEXT)
        w_l = mono_label(right, size=14, bold=True, color=color, halign="right",
                         size_hint_x=None, width=dp(150), height=dp(22))
        top.add_widget(w_l)
        top.bind(minimum_height=top.setter("height"))
        name_l.bind(height=lambda *_a: setattr(top, "height", max(name_l.height, dp(22))))
        top.height = max(name_l.height, dp(22))
        blk.add_widget(top)
        meta = BoxLayout(size_hint_y=None, height=dp(26), spacing=dp(8))
        if sug is None:
            tag = "İlk kez"
        else:
            tag = suggest_tag({"suggestReason": sug["reason"], "suggestInfo": sug})
        tag_bg = ACCENT_SOFT if ex["trend"] == "up" else RAISED
        tag_fg = ACCENT if ex["trend"] == "up" else MUTED
        meta.add_widget(chip(tag, bg=tag_bg, fg=tag_fg, height=dp(24)))
        meta.add_widget(mono_label(tgt or "hedef yok", size=12.5, color=MUTED, height=dp(24)))
        blk.add_widget(meta)
        if sug is None:
            why = "Kaydın yok · rahat bir ağırlıkla başla, tekrarları hedef aralıkta tut"
        else:
            why = suggest_text({"suggestReason": sug["reason"], "suggestInfo": sug})
        if ex.get("depends"):
            why += " · bu haftaki önceki antrenmanda da var, onun sonucuna göre değişebilir"
        if why:
            blk.add_widget(label(why[:1].upper() + why[1:], size=12, color=MUTED))
        return blk

    def _open_wizard(self):
        plan = self._plan()
        if plan is not None:
            self.manager.current = "plan"
            plan.open_wizard()

    def render_active_session(self, state):
        """Tek hareket odakli duzen: ust bilgi (sabit) + dinlenme/geri al seritleri
        (sadece gerektiginde) + hareket kartlari. Sadece uzerinde calisilan hareket
        acik; digerleri tek satir, dokununca acilir. Hareketin hedef setleri bitince
        siradaki hareket kendiliginden acilir."""
        sess = state["activeSession"]
        names = [e["name"] for e in sess["exercises"]]
        if getattr(self, "_open_name", None) not in names:
            nxt = next((e["name"] for e in sess["exercises"] if card_status(e) != "done"), None)
            self._open_name = nxt

        header = BoxLayout(orientation="vertical", size_hint_y=None, height=dp(86),
                           padding=[dp(16), dp(12), dp(16), dp(12)], spacing=dp(3))
        bg_rect(header, CARD, radius=0)
        title_row = BoxLayout(size_hint_y=None, height=dp(30), spacing=dp(8))
        title_row.add_widget(heading(sess.get("dayName") or "Serbest antrenman", size=23, height=dp(30)))
        if sess.get("isDeload"):
            wrap = BoxLayout(size_hint=(None, None), size=(dp(72), dp(30)), padding=(0, dp(2)))
            wrap.add_widget(chip("Deload", width=dp(72)))
            title_row.add_widget(wrap)
        header.add_widget(title_row)
        self._progress_lbl = label(progress_text(sess), size=13, color=MUTED, height=dp(18))
        header.add_widget(self._progress_lbl)
        # Ilerleme cubugu: tamamlanan hareket orani
        bar = Widget(size_hint_y=None, height=dp(5))
        bg_rect(bar, RAISED, radius=dp(3))
        with bar.canvas.after:
            Color(*ACCENT)
            fill = RoundedRectangle(pos=bar.pos, size=(0, dp(5)), radius=[dp(3)])
        self._progress_fill = (bar, fill)

        def upd_fill(*_):
            sess_ = App.get_running_app().state.get("activeSession") or {}
            exs = sess_.get("exercises", [])
            frac = (sum(1 for e in exs if card_status(e) == "done") / len(exs)) if exs else 0
            fill.pos = bar.pos
            fill.size = (bar.width * frac, bar.height)
        bar.bind(pos=upd_fill, size=upd_fill)
        self._upd_progress_fill = upd_fill
        header.add_widget(Widget(size_hint_y=None, height=dp(4)))
        header.add_widget(bar)
        ev = getattr(self, "_progress_ev", None)
        if ev is None:
            self._progress_ev = Clock.schedule_interval(lambda *_: self.refresh_progress(), 30)

        scroll = ScrollView()
        col = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(10),
                        padding=[dp(12), dp(12), dp(12), dp(20)])
        col.bind(minimum_height=col.setter("height"))
        self._cards = {}
        for i, ex in enumerate(sess["exercises"]):
            card = self.exercise_card(state, sess, ex, i)
            self._cards[ex["name"]] = card
            col.add_widget(card)
        if not sess["exercises"]:
            col.add_widget(label("Bu antrenmanda henüz hareket yok. Aşağıdan ekle.", color=MUTED))

        add_ex = styled_button("+ Hareket Ekle", color=RAISED, text_color=TEXT)
        add_ex.bind(on_release=lambda *_: self.add_adhoc_exercise())
        col.add_widget(add_ex)
        finish = styled_button("Antrenmanı Bitir")
        finish.bind(on_release=lambda *_: self.finish_session_ui())
        col.add_widget(finish)
        discard = Button(text="Antrenmanı sil", size_hint_y=None, height=dp(40),
                         background_color=TRANSPARENT, color=DANGER, font_size=sp_(14))
        discard.bind(on_release=lambda *_: self.confirm_discard_session())
        col.add_widget(discard)
        scroll.add_widget(col)
        self._scroll = scroll

        wrapper = BoxLayout(orientation="vertical")
        wrapper.add_widget(header)
        wrapper.add_widget(self._build_undo_row())
        wrapper.add_widget(self._build_rest_bar())
        wrapper.add_widget(scroll)
        return wrapper

    def open_exercise(self, name):
        """Kapali bir hareket kartini acar (digerleri kapanir) ve ona kaydirir."""
        self._open_name = name
        self.render()
        card = (getattr(self, "_cards", None) or {}).get(name)
        sc = getattr(self, "_scroll", None)
        if card is not None and sc is not None:
            Clock.schedule_once(lambda *_: sc.scroll_to(card, padding=dp(10), animate=False), 0)

    def refresh_progress(self):
        app = App.get_running_app()
        sess = app.state.get("activeSession")
        lbl = getattr(self, "_progress_lbl", None)
        if not sess:
            ev = getattr(self, "_progress_ev", None)
            if ev is not None:
                ev.cancel()
                self._progress_ev = None
            return False
        if lbl is not None:
            lbl.text = progress_text(sess)
        upd = getattr(self, "_upd_progress_fill", None)
        if upd is not None:
            upd()
        return None

    # Eski ad (diger yerlerden cagriliyor olabilir)
    def refresh_tonnage(self):
        self.refresh_progress()

    # ------------------------------------------------------------------
    # Dinlenme sayaci
    # ------------------------------------------------------------------
    # Zaman duvar saatine (time.time) gore hesaplanir, sayac tick sayarak
    # DEGIL: uygulama arka plana gidip gelse bile kalan sure dogru kalir.
    def _rest_state(self):
        if not hasattr(self, "_rest"):
            self._rest = {"end": None, "done": False, "ev": None}
        return self._rest

    def rest_mode(self):
        r = self._rest_state()
        if r["done"]:
            return "done"
        return "running" if r["end"] is not None else "idle"

    def _rest_default(self):
        app = App.get_running_app()
        return core.clamp_rest_seconds((app.state.get("settings") or {}).get("restSeconds"))

    def start_rest(self, seconds=None):
        r = self._rest_state()
        self.stop_rest(refresh=False)
        r["end"] = time.time() + (seconds if seconds is not None else self._rest_default())
        r["done"] = False
        r["ev"] = Clock.schedule_interval(self._rest_tick, 0.5)
        self._rest_refresh()

    def stop_rest(self, refresh=True):
        r = self._rest_state()
        if r["ev"] is not None:
            r["ev"].cancel()
            r["ev"] = None
        r["end"] = None
        r["done"] = False
        if refresh:
            self._rest_refresh()

    def _rest_tick(self, *_):
        r = self._rest_state()
        if r["end"] is None:
            return False
        if r["end"] - time.time() <= 0:
            if r["ev"] is not None:
                r["ev"].cancel()
                r["ev"] = None
            r["end"] = None
            r["done"] = True
            vibrate()
        self._rest_refresh()
        return None

    def rest_adjust(self, delta):
        """Calisirken: kalan sureyi, beklerken: varsayilan dinlenmeyi +/- delta."""
        app = App.get_running_app()
        r = self._rest_state()
        if r["end"] is not None:
            r["end"] = max(time.time() + 1, r["end"] + delta)
        elif not r["done"]:
            settings = app.state.setdefault("settings", {})
            settings["restSeconds"] = core.clamp_rest_seconds(self._rest_default() + delta)
            app.save()
        self._rest_refresh()

    def _rest_action(self, *_):
        mode = self.rest_mode()
        if mode == "idle":
            self.start_rest()
        else:
            self.stop_rest()

    def _rest_refresh(self):
        lbl = getattr(self, "_rest_lbl", None)
        btn = getattr(self, "_rest_btn", None)
        if lbl is None or btn is None:
            return
        mode = self.rest_mode()
        r = self._rest_state()
        if mode == "running":
            left = int(r["end"] - time.time() + 0.999)
            lbl.text = f"Dinlenme  {fmt_clock(left)}"
            lbl.color = TEXT
            btn.text = "Atla"
        elif mode == "done":
            lbl.text = "Süre doldu · sıra sende"
            lbl.color = ACCENT
            btn.text = "Kapat"
        else:
            lbl.text = f"Dinlenme  {fmt_clock(self._rest_default())}"
            lbl.color = MUTED
            btn.text = "Başlat"
        # Sade gorunum: serit sadece sayac calisirken / sure dolunca gorunur.
        bar = getattr(self, "_rest_bar", None)
        if bar is not None:
            shown = mode != "idle"
            bar.height = dp(62) if shown else 0
            bar.opacity = 1 if shown else 0
            bar.disabled = not shown

    def _build_rest_bar(self):
        # Dis kutu (gizle/goster icin yukseklik) + icinde yuvarlak "hap" serit
        bar = BoxLayout(size_hint_y=None, height=dp(62), padding=[dp(12), dp(8), dp(12), 0])
        pill = BoxLayout(spacing=dp(6), padding=[dp(12), dp(6), dp(6), dp(6)])
        bg_rect(pill, RAISED, radius=dp(16))
        icon = LineIcon(kind="timer", color=list(ACCENT), size_hint=(None, 1), width=dp(22))
        self._rest_lbl = mono_label("", size=16, bold=True, color=TEXT, height=dp(40))
        minus = styled_button("−15", color=RAISED, text_color=TEXT, font_size=sp_(14),
                              size_hint_x=None, width=dp(54), height=dp(40))
        plus = styled_button("+15", color=RAISED, text_color=TEXT, font_size=sp_(14),
                             size_hint_x=None, width=dp(54), height=dp(40))
        self._rest_btn = styled_button("Başlat", color=BG, text_color=TEXT, font_size=sp_(14),
                                       size_hint_x=None, width=dp(72), height=dp(40))
        minus.bind(on_release=lambda *_: self.rest_adjust(-15))
        plus.bind(on_release=lambda *_: self.rest_adjust(15))
        self._rest_btn.bind(on_release=self._rest_action)
        self._rest_minus, self._rest_plus = minus, plus
        for w in (icon, self._rest_lbl, minus, plus, self._rest_btn):
            pill.add_widget(w)
        bar.add_widget(pill)
        self._rest_bar = bar
        self._rest_refresh()
        return bar

    # ------------------------------------------------------------------
    # Set silmeyi geri alma
    # ------------------------------------------------------------------
    UNDO_SECONDS = 8

    def _clear_undo(self):
        u = getattr(self, "_undo", None)
        if u and u.get("ev") is not None:
            u["ev"].cancel()
        self._undo = None
        row = getattr(self, "_undo_row", None)
        if row is not None:
            self._undo_apply_visibility()

    def _undo_apply_visibility(self):
        row = self._undo_row
        shown = getattr(self, "_undo", None) is not None
        row.height = dp(44) if shown else 0
        row.opacity = 1 if shown else 0
        row.disabled = not shown

    def _build_undo_row(self):
        row = BoxLayout(size_hint_y=None, height=0, spacing=dp(6),
                        padding=[dp(12), dp(2), dp(12), dp(2)], opacity=0, disabled=True)
        bg_rect(row, BORDER, radius=0)
        row.add_widget(mono_label("Set silindi", size=14, color=TEXT, height=dp(40)))
        btn = styled_button("Geri al", color=ACCENT, text_color=ACCENT_DARK,
                            size_hint_x=None, width=dp(96), height=dp(40))
        btn.bind(on_release=lambda *_: self.undo_remove_set())
        row.add_widget(btn)
        self._undo_row = row
        self._undo_btn = btn
        self._undo_apply_visibility()
        return row

    def offer_undo(self, ex_index, ex_name, set_index, removed):
        self._clear_undo()
        ev = Clock.schedule_once(lambda *_: self._clear_undo(), self.UNDO_SECONDS)
        self._undo = {"ex_index": ex_index, "ex_name": ex_name,
                      "set_index": set_index, "set": removed, "ev": ev}
        if getattr(self, "_undo_row", None) is not None:
            self._undo_apply_visibility()

    def undo_remove_set(self):
        app = App.get_running_app()
        u = getattr(self, "_undo", None)
        sess = app.state.get("activeSession")
        self._clear_undo()
        if not u or not sess:
            return
        exs = sess.get("exercises", [])
        if u["ex_index"] >= len(exs) or exs[u["ex_index"]]["name"] != u["ex_name"]:
            toast(app, "Geri alınamadı")
            return
        core.restore_set(app.state, u["ex_index"], u["set_index"], u["set"])
        app.save()
        self.render(keep_scroll=True)

    def _build_deload_strip(self, advice):
        """Deload zamani geldiyse tek satirlik serit; dokununca aciklama penceresi."""
        strip = ClickableRow(size_hint_y=None, height=dp(44), spacing=dp(8), padding=(dp(12), dp(12)))
        bg_rect(strip, CARD)
        strip.add_widget(label("DELOAD ZAMANI", size=14, bold=True, color=ACCENT, size_hint_x=None,
                               width=dp(130)))
        strip.add_widget(label(advice["reasons"][0] if advice["reasons"] else "", size=13, color=MUTED))
        strip.add_widget(label("›", size=20, color=MUTED, size_hint_x=None, width=dp(16)))
        strip.bind(on_release=lambda *_: self.open_deload_info(advice))
        self._deload_strip = strip
        return strip

    def open_deload_info(self, advice):
        app = App.get_running_app()
        content = BoxLayout(orientation="vertical", spacing=dp(10), padding=dp(12), size_hint_y=None)
        content.bind(minimum_height=content.setter("height"))
        content.add_widget(label(" · ".join(advice["reasons"]) + ".", size=15, color=TEXT))
        content.add_widget(label("Bir günü \"Deload\" ile başlat: set sayısı azalır, ağırlığı yaklaşık "
                                 "%10-20 hafiflet. Bir hafta sonra normale dön.", size=13, color=MUTED))
        row = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
        later = styled_button("Bu hafta değil", color=RAISED, text_color=TEXT, height=dp(44))
        ok = styled_button("Tamam", height=dp(44))
        row.add_widget(later)
        row.add_widget(ok)
        content.add_widget(row)
        popup = Popup(title="Deload zamanı", content=content, size_hint=(0.9, None))

        def snooze(*_):
            core.snooze_deload(app.state)
            app.save()
            popup.dismiss(animation=False)
            toast(app, "Deload uyarısı 1 hafta ertelendi")
            self.render(keep_scroll=True)
        later.bind(on_release=snooze)
        ok.bind(on_release=lambda *_: popup.dismiss(animation=False))
        fit_popup_to_content(popup, content)
        popup.open(animation=False)
        return popup

    def ask_feel(self, session_id):
        """Antrenman sonu tek dokunusluk geri bildirim: Kolay / Tam yerinde / Cok zordu.
        Bir sonraki onerilerde kullanilir (zor: bir antrenman daha bekle, kolay: buyuk adim)."""
        app = App.get_running_app()
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(12), size_hint_y=None)
        content.bind(minimum_height=content.setter("height"))
        sess = next((s for s in app.state["history"] if s.get("id") == session_id), None)
        if sess is not None:
            content.add_widget(mono_label(session_summary(sess), size=15, bold=True, color=TEXT,
                                          height=dp(22)))
        content.add_widget(label("Bir sonraki ağırlık önerileri buna göre ayarlanır.",
                                 size=13, color=MUTED))
        popup = Popup(title="Antrenman nasıldı?", content=content, size_hint=(0.9, None))

        def pick(feel):
            if feel is not None:
                core.set_session_feel(app.state, session_id, feel)
                app.save()
                toast(app, "Kaydedildi")
            popup.dismiss(animation=False)

        for feel, text in (("easy", "Kolay"), ("ok", "Tam yerinde"), ("hard", "Çok zordu")):
            b = styled_button(text, color=RAISED, text_color=TEXT, height=dp(48))
            b.bind(on_release=lambda *_a, f=feel: pick(f))
            content.add_widget(b)
        skip = styled_button("Geç", color=BORDER, text_color=MUTED, height=dp(40))
        skip.bind(on_release=lambda *_a: pick(None))
        content.add_widget(skip)
        fit_popup_to_content(popup, content)
        popup.open(animation=False)
        return popup

    def finish_session_ui(self):
        """Antrenmani bitirir. Hic CALISMA seti girilmediyse (bos ya da sadece
        isinma) gecmise kayit dusmeyecegi icin once onay ister; toast gercegi soyler."""
        app = App.get_running_app()

        def do_finish():
            saved = core.finish_session(app.state)
            self.stop_rest(refresh=False)
            self._clear_undo()
            self._open_name = None
            app.save()
            if saved:
                newest = core._history_newest_first(app.state)[0]
                toast(app, "ANTRENMAN KAYDEDİLDİ · " + session_summary(newest))
            else:
                toast(app, "Çalışma seti olmadığı için kaydedilmedi")
            self.render()
            if saved and (app.state.get("settings") or {}).get("askFeel", True):
                self.ask_feel(core._history_newest_first(app.state)[0]["id"])

        if core.session_has_working_sets(app.state.get("activeSession")):
            do_finish()
        else:
            confirm_dialog(
                "Antrenmanı Bitir",
                "Hiç çalışma seti girmedin. Antrenman geçmişe KAYDEDİLMEDEN kapatılacak. Devam edilsin mi?",
                do_finish, confirm_text="Evet, Kapat")

    def confirm_discard_session(self):
        # KOK NEDEN (yanlislikla dokunma riski): bu buton ONCEDEN hicbir onay
        # istemeden TEK dokunusla butun antrenmani (o ana kadar girilen tum
        # setleri) siliyordu - antrenman sirasinda telefon elde/terlemisken
        # en riskli buton tam olarak buydu. Artik diger tum yikici islemlerle
        # (gunu sil, kaydi sil, verileri sifirla) AYNI onay deseni kullaniyor.
        app = App.get_running_app()

        def on_confirm():
            core.discard_session(app.state)
            self.stop_rest(refresh=False)
            self._clear_undo()
            app.save()
            self.render()

        confirm_dialog(
            "Antrenmanı Sil",
            "Bu antrenmanı silmek istediğine emin misin? Şimdiye kadar "
            "girdiğin tüm setler kaybolacak. Bu işlem geri alınamaz.",
            on_confirm)

    def add_adhoc_exercise(self):
        # _build_exercise_picker()'daki AYNI donma hissi buradaki hareket
        # listesinde de vardi - AYNI ortak yardimci burada da kullaniliyor.
        # Detay icin _build_exercise_picker()'in basindaki yorum bloguna bak.
        app = App.get_running_app()

        def on_pick(name):
            added = core.add_exercise_to_session(app.state, name)
            if added:
                app.save()
            else:
                toast(app, "Bu hareket zaten antrenmanda")
            self.render(keep_scroll=True)

        self._build_exercise_picker("Hareket Ekle", on_pick)

    def confirm_remove_exercise(self, sess, idx, name):
        # KOK NEDEN (yanlislikla dokunma riski): antrenman sirasinda bir
        # hareketi karttan cikaran "×" ONCEDEN hicbir onay istemeden TEK
        # dokunusla o harekete o ana kadar girilmis TUM setleri de birlikte
        # siliyordu. Antrenman sirasinda telefon elde/terlemisken bu, "Antrenmanı
        # Sil" kadar tehlikeli bir yanlislik riskiydi - simdi ayni onay deseni
        # burada da var.
        app = App.get_running_app()

        def on_confirm():
            sess["exercises"].pop(idx)
            self._clear_undo()
            app.save()
            self.render(keep_scroll=True)

        confirm_dialog(
            "Hareketi Çıkar",
            f'"{name}" hareketini antrenmandan çıkarmak istediğine emin misin? '
            "Bu harekete girdiğin setler varsa onlar da silinir.",
            on_confirm, confirm_text="Evet, Çıkar")

    def open_suggestion_info(self, ex):
        """Oneri satirina dokununca: onerinin nedeni ve ne yapilacagi."""
        content = BoxLayout(orientation="vertical", spacing=dp(10), padding=dp(12), size_hint_y=None)
        content.bind(minimum_height=content.setter("height"))
        content.add_widget(mono_label(f"{fmt_weight(ex['suggestedWeight'])} · {suggest_tag(ex)}", size=18,
                                      bold=True, color=ACCENT if ex.get("suggestReason") == "ceiling" else TEXT,
                                      height=dp(26)))
        txt = suggest_text(ex)
        content.add_widget(label(txt[:1].upper() + txt[1:] + ".", size=14, color=TEXT))
        ok = styled_button("Tamam", color=RAISED, text_color=TEXT, height=dp(44))
        content.add_widget(ok)
        popup = Popup(title=f"Öneri · {ex['name']}", content=content, size_hint=(0.9, None))
        ok.bind(on_release=lambda *_: popup.dismiss(animation=False))
        fit_popup_to_content(popup, content)
        popup.open(animation=False)
        return popup

    def exercise_card(self, state, sess, ex, idx):
        """Hareket karti. Kapaliyken tek satir (ad + set durumu); acikken oneri,
        setler ve set ekleme formu. Set eklenince/silinince sadece BU kart
        yeniden kurulur (tum ekran degil)."""
        app = App.get_running_app()
        card = Card(size_hint_y=None)
        card.spacing = dp(6)
        card.bind(minimum_height=card.setter("height"))
        # prev_max gecmise bakar; aktif seanstaki set ekleme/silme gecmisi
        # degistirmez - kartin omru boyunca sabit, bir kez hesaplanir.
        prev_max = core.max_weight_for(state, ex["name"])
        # Son girilen CALISMA seti degerleri: her setten sonra form oneriye geri
        # donmesin, ayni degerler tekrar girilmek zorunda kalinmasin.
        last = {"w": None, "r": None, "rir": None}

        def open_edit(si):
            """Girilmis bir setin agirlik/tekrar degerini duzeltme penceresi."""
            if si >= len(ex["sets"]):
                return
            st = ex["sets"][si]
            w0 = round_display_weight(to_display_weight(st["weight"]))
            r0 = st["reps"]
            content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(12), size_hint_y=None)
            content.bind(minimum_height=content.setter("height"))
            w_max = 500 if weight_unit() == "kg" else 1100
            ew = make_stepper(f"Ağırlık ({weight_unit()})", w0,
                              step=_form_weight_step(state, ex["name"]), decimals=True, max_val=w_max,
                              manual=True)
            er = make_stepper("Tekrar", r0, step=1)
            for wdg in (ew, er):
                content.add_widget(wdg)
            save_btn = styled_button("Kaydet", color=ACCENT, text_color=(0.07, 0.08, 0.06, 1))
            content.add_widget(save_btn)
            popup = Popup(title="Seti Düzenle", content=content, size_hint=(0.9, None))
            fit_popup_to_content(popup, content)

            def do_save(*_a):
                w, r = ew.value, er.value
                if w is None or not r:
                    toast(app, "Geçerli değer gir")
                    return
                # Agirlik DEGISMEDIYSE depodaki kesin kg degeri korunur.
                new_w = st["weight"] if w == w0 else to_storage_kg(w)
                try:
                    core.update_set(state, idx, si, new_w, int(r), st.get("rir"))
                except ValueError:
                    toast(app, "Geçerli değer gir")
                    return
                popup.dismiss(animation=False)
                app.save()
                rebuild()
                self.refresh_progress()

            save_btn.bind(on_release=do_save)
            popup.open(animation=False)

        def build_collapsed(working, tsets):
            status = card_status(ex)
            row = ClickableRow(size_hint_y=None, height=dp(40), spacing=dp(12), padding=(0, dp(8)))
            circ = Widget(size_hint=(None, None), size=(dp(24), dp(24)))
            if status == "done":
                bg_rect(circ, ACCENT, radius=dp(12))
                circ.add_widget(LineIcon(kind="check", color=list(ACCENT_DARK), size=(dp(24), dp(24))))
                circ.bind(pos=lambda w, *_a: setattr(w.children[0], "pos", w.pos))
            else:
                with circ.canvas.before:
                    Color(*(ACCENT if status == "active" else BORDER))
                    ring = Line(circle=(0, 0, dp(11)), width=1.5)
                circ.bind(pos=lambda w, *_a, r=ring: setattr(r, "circle", (w.center_x, w.center_y, dp(10.5))))
            row.add_widget(circ)
            row.add_widget(label(ex["name"], size=15, bold=True,
                                 color=MUTED if status == "done" else TEXT))
            if status == "done":
                right, rc = (f"{len(working)}/{tsets}" if tsets else "Tamam"), ACCENT
            elif tsets:
                right, rc = f"{len(working)}/{tsets} set", MUTED
            else:
                right, rc = (f"{len(working)} set" if working else "başla ›"), MUTED
            row.add_widget(mono_label(right, size=13, color=rc, halign="right",
                                      size_hint_x=None, width=dp(84)))
            row.bind(on_release=lambda *_: self.open_exercise(ex["name"]))
            card.collapsed_row = row
            card.add_widget(row)

        def rebuild(*_):
            card.clear_widgets()
            apply_card_status(card, card_status(ex))
            working = [s for s in ex["sets"] if not s.get("isWarmup")]
            tsets = ex.get("targetSets")
            card.expanded = (getattr(self, "_open_name", None) == ex["name"])
            card.collapsed_row = None
            card.suggest_row = None
            if not card.expanded:
                build_collapsed(working, tsets)
                return

            head = BoxLayout(size_hint_y=None, height=dp(32))
            head.add_widget(label(ex["name"], size=17, bold=True))
            rm_ex = Button(text="×", size_hint=(None, None), size=(ICON_BTN_SIZE, ICON_BTN_SIZE), background_color=TRANSPARENT, color=MUTED, font_size=sp_(18))
            rm_ex.bind(on_release=lambda *_: self.confirm_remove_exercise(sess, idx, ex["name"]))
            head.add_widget(rm_ex)
            card.add_widget(head)

            parts = [f"{len(working)}/{tsets} set" if tsets else f"{len(working)} set"]
            if tsets and len(working) >= tsets:
                parts.append("tamam")
            lo, hi = ex.get("targetRepsMin"), ex.get("targetRepsMax")
            if lo or hi:
                parts.append(f"{lo or hi}–{hi or lo} tekrar" if lo != hi else f"{lo} tekrar")
            if prev_max:
                parts.append(f"rekor {fmt_weight(prev_max)}")
            card.add_widget(label(" · ".join(parts), size=13.5, color=MUTED, height=dp(18)))

            if ex.get("suggestedWeight") is not None:
                go_up = ex.get("suggestReason") == "ceiling"
                sug = ClickableRow(size_hint_y=None, height=dp(48), spacing=dp(8), padding=(dp(12), dp(10)))
                bg_rect(sug, RAISED, radius=dp(14))
                sug.add_widget(label("Öneri", size=13, bold=True, color=ACCENT if go_up else STEEL,
                                     size_hint_x=None, width=dp(48), height=dp(28)))
                sug.add_widget(mono_label(fmt_weight(ex["suggestedWeight"]), size=17, bold=True, color=TEXT,
                                          height=dp(28)))
                tag_txt = suggest_tag(ex)
                tag = chip(tag_txt, bg=ACCENT_SOFT if go_up else CARD, fg=ACCENT if go_up else MUTED,
                           width=dp(max(64, len(tag_txt) * 8 + 24)), height=dp(28))
                sug.add_widget(tag)
                sug.add_widget(label("i", size=14, bold=True, color=FAINT, size_hint_x=None, width=dp(12),
                                     height=dp(28)))
                sug.bind(on_release=lambda *_: self.open_suggestion_info(ex))
                card.suggest_row = sug
                card.add_widget(sug)
            if ex.get("note"):
                card.add_widget(label(ex["note"], size=13, color=FAINT))

            work_no = 0
            for si, s in enumerate(ex["sets"]):
                row = BoxLayout(size_hint_y=None, height=dp(34), spacing=dp(6))
                if not s.get("isWarmup"):
                    work_no += 1
                flag = "ISI" if s.get("isWarmup") else str(work_no)
                row.add_widget(mono_label(f"{flag}", size=14, color=MUTED, width=dp(28)))
                # agirlik x tekrar: dokununca set duzenleme penceresi
                tap = ClickableRow(size_hint_x=1, spacing=dp(6))
                tap.add_widget(mono_label(f"{fmt_weight(s['weight'])} × {s['reps']}", size=15,
                                          color=FAINT if s.get("isWarmup") else TEXT))
                tap.bind(on_release=lambda *_a, j=si: open_edit(j))
                row.add_widget(tap)
                rm = Button(text="×", size_hint=(None, None), size=(ICON_BTN_SIZE, ICON_BTN_SIZE), background_color=TRANSPARENT, color=MUTED, font_size=sp_(17))

                def do_remove(*_a, j=si):
                    removed = core.remove_set(state, idx, j)
                    app.save()
                    rebuild()
                    self.refresh_progress()
                    self.offer_undo(idx, ex["name"], j, removed)
                rm.bind(on_release=do_remove)
                row.add_widget(rm)
                card.add_widget(row)

            # Set formu: klavyesiz +/- (agirliga dokununca sayi tus takimi)
            _sw = ex.get("suggestedWeight") or ex.get("targetWeight")
            _w0 = last["w"] if last["w"] is not None else round_display_weight(to_display_weight(_sw))
            _r0 = last["r"] if last["r"] is not None else ex.get("targetRepsMin")
            w_max = 500 if weight_unit() == "kg" else 1100
            form = BoxLayout(size_hint_y=None, height=dp(72), spacing=dp(10))
            w_stepper = make_stepper(f"Ağırlık ({weight_unit()})", _w0,
                                     step=_form_weight_step(state, ex["name"]), decimals=True,
                                     max_val=w_max, manual=True)
            r_stepper = make_stepper("Tekrar", _r0, step=1)
            form.add_widget(w_stepper)
            form.add_widget(r_stepper)
            card.add_widget(form)

            actions = BoxLayout(size_hint_y=None, height=dp(50), spacing=dp(10))
            warm_toggle = ToggleButton(text="Isınma", background_normal="", background_down="",
                                       background_color=TRANSPARENT, color=MUTED, size_hint_x=None, width=dp(100),
                                       font_name="Roboto", bold=True, font_size=sp_(14.5))
            _wbg = bg_rect(warm_toggle, CARD, radius=dp(RADIUS))
            with warm_toggle.canvas.before:
                _wln_col = Color(*BORDER)
                _wln = Line(rounded_rectangle=(0, 0, 10, 10, dp(RADIUS)), width=1.15)
            warm_toggle.bind(pos=lambda w, *_a: setattr(_wln, "rounded_rectangle", (w.x + .75, w.y + .75, w.width - 1.5, w.height - 1.5, dp(RADIUS))),
                             size=lambda w, *_a: setattr(_wln, "rounded_rectangle", (w.x + .75, w.y + .75, w.width - 1.5, w.height - 1.5, dp(RADIUS))))

            def _warm_paint(w, st_):
                on = st_ == "down"
                _wbg.rgba = SELECTED if on else CARD
                _wln_col.rgba = ACCENT if on else BORDER
                w.color = ACCENT if on else MUTED
            warm_toggle.bind(state=_warm_paint)
            add_btn = styled_button("+ Seti ekle", height=dp(50))
            actions.add_widget(warm_toggle)
            actions.add_widget(add_btn)
            card.add_widget(actions)

            def submit(*_):
                w = w_stepper.value
                r = r_stepper.value
                # 0 kg GECERLI (vucut agirligi); bos agirlik ya da 0 tekrar reddedilir.
                if w is None or not r:
                    toast(app, "Geçerli değer gir")
                    return
                is_warm = warm_toggle.state == "down"
                try:
                    is_pr = core.add_set(state, idx, to_storage_kg(w), int(r), is_warmup=is_warm, rir=None)
                except ValueError:
                    toast(app, "Geçerli değer gir")
                    return
                if not is_warm:
                    last.update(w=w, r=int(r))
                app.save()
                if is_pr:
                    toast(app, "YENİ REKOR — PR!")
                if not is_warm:
                    self.start_rest()
                self.refresh_progress()
                if card_status(ex) == "done":
                    # Hedef setler bitti: siradaki tamamlanmamis harekete gec.
                    exs = sess["exercises"]
                    order = exs[idx + 1:] + exs[:idx]
                    nxt = next((e["name"] for e in order if card_status(e) != "done"), None)
                    if nxt is not None:
                        self.open_exercise(nxt)
                        return
                rebuild()

            add_btn.bind(on_release=submit)

        rebuild()
        return card
