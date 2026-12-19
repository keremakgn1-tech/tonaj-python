"""
Tonaj - Kivy arayuzu icin uctan uca "duman testi" (smoke test).

main.py'yi GERCEK bir Kivy Window/Clock ile (xvfb + SDL "dummy" video
suruculeriyle headless olarak) baslatip ekranlar arasinda gercek
dokunma/tiklama olaylari simule eder. core.py'nin aksine bu dosya Kivy'ye
BAGIMLIDIR ve calismasi icin sistemde Kivy + xvfb kurulu olmasini gerektirir
(bkz. .github/workflows/build-apk.yml'deki "UI duman testini calistir" adimi).

Bu dosya, bu oturumda cozulen "kayma" (popup render glitch) hatasi basta
olmak uzere, defalarca elle telefonda test edilerek bulunan davranis
kurallarinin HEPSINI bir daha bozulmadan kalici olarak kod icinde tutar -
daha once SADECE gecici bir calisma dizininde duruyordu ve repoya hic
kaydedilmemisti (kod incelemesinde bulunan bir eksiklik).

Calistirmak icin (repo kokunden): xvfb-run -a python3 tests/smoke_test.py
"""
import os, sys, tempfile, time, traceback
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kivy.clock import Clock
from kivy.uix.popup import Popup
from kivy.uix.textinput import TextInput
from kivy.uix.recycleview import RecycleView
from kivy.core.window import Window
import main
import core

# KOK NEDEN (once sebepsiz gorunen "Düzenle butonu bulunamadi" tipi
# kaskad hatalari - hepsi tek bir yerden geliyordu): main.get_data_path()
# durumu App.user_data_dir (ör. ~/.config/tonaj/tonaj_state.json) altina
# yaziyor - bu, repo disinda, calisma dizininden BAGIMSIZ, KALICI bir yer.
# Onceki bir duman testi calismasi yarida kesilir/patlarsa (ör. Ctrl-C,
# CI runner'in ani sonlandirilmasi) orada YARIM KALMIS bir aktif seans
# (activeSession) diskte kalabiliyordu; bir SONRAKI test calismasi bu
# eski durumu MIRAS ALIP uygulamayi "planlayici" yerine "aktif seans"
# ekraniyla acardi - butun "Düzenle"/"+ Hareket" vb. testleri bu yuzden
# baştan patlardi (bu calisma dizinindeki tonaj_state.json'i silmek YETERSIZ
# kaliyordu, cunku gercek dosya oradaydi). DUZELTME: her duman testi
# calismasi kendi izole, gecici veri dizinini kullansin - baska hicbir
# calismadan durum miras almasin, boylece test HER ZAMAN temiz/sifir
# durumdan baslar ve calistirilma sirasi/gecmisinden bagimsiz hale gelir.
_smoke_data_dir = tempfile.mkdtemp(prefix="tonaj_smoke_")
main.get_data_path = lambda: os.path.join(_smoke_data_dir, "tonaj_state.json")

errors = []

def safe(step_name, fn):
    try:
        fn()
        print(f"OK   - {step_name}")
    except Exception as e:
        print(f"FAIL - {step_name}: {e!r}")
        traceback.print_exc()
        errors.append((step_name, e))

app = main.TonajApp()
root = app.build()
# KOK NEDEN (bu testin kendisindeki bir eksiklik - Gecmis ekranindaki genislik
# hatasini arastirirken bulundu): normalde App.run() cagirdiginda Kivy
# otomatik olarak Window.add_widget(root) yapar - boylece root'un (ve butun
# alt agacinin) boyutu GERCEKTEN Window boyutuna baglanir. Bu duman testi
# app.run() DEGIL sadece app.build() cagiriyor, yani root hicbir zaman
# Window'a eklenmiyordu - root (ve ona bagli her sey) Kivy'nin varsayilan
# widget boyutunda (100x100) KALIYORDU. Bugune kadarki testler bunu fark
# etmedi cunku hicbiri GERCEK piksel genislik/boyut degeri kontrol etmiyordu
# (hepsi metin/durum kontrolu ya da dogrudan on_press/on_release dispatch'i
# kullaniyordu - gercek ekran koordinatlarina ihtiyaç duymuyordu). DUZELTME:
# App.run()'in yaptigi ayni baglamayi burada da yapiyoruz, boylece testler
# ARTIK gercek cihazdaki gibi Window boyutuna gore duzenlenen bir agac
# uzerinde calisiyor - piksel genislik/yukseklik regresyonlarini (ornegin
# bu oturumda bulunan Gecmis ekrani genislik hatasi) artik yakalayabiliyoruz.
Window.add_widget(root)
Window.size = Window.size  # boyutu HEMEN root'a yaymak icin resize tetikle

def click(btn):
    # Simulate a real tap: dispatch press+release like Kivy would.
    btn.dispatch("on_press")
    btn.dispatch("on_release")

def _norm(t):
    # Arayuz metinleri artik normal yazimla (BUYUK HARF degil); testler
    # buyuk/kucuk harf duyarsiz karsilastirir (Turkce I/i kurallariyla).
    from shared import tr_upper
    return tr_upper(t) if isinstance(t, str) else t

def find_text(container, text, exact=True):
    want = _norm(text)
    for w in container.walk():
        if hasattr(w, "text") and isinstance(w.text, str):
            got = _norm(w.text)
            if (got == want) if exact else (want in got):
                return w
    return None

def find_all_text(container, text):
    want = _norm(text)
    return [w for w in container.walk() if hasattr(w, "text") and isinstance(w.text, str) and _norm(w.text) == want]

def top_popup(title=None):
    for w in reversed(Window.children):
        if isinstance(w, Popup) and (title is None or w.title == title):
            return w
    return None


def _explain(screen=None):
    """Acik hareket kartindaki ONERI satirina dokunup aciklama penceresindeki
    tum metni dondurur (pencereyi kapatir). Oneri yoksa ''."""
    screen = screen or program_screen
    rows = [w for w in screen.walk() if getattr(w, "suggest_row", None) is not None]
    if not rows:
        return ""
    rows[0].suggest_row.dispatch("on_release")
    pop = top_popup()
    txt = " ".join(w.text for w in pop.walk() if hasattr(w, "text") and isinstance(w.text, str))
    pop.dismiss(animation=False)
    return txt.lower()   # aciklama cumle basi buyuk harfle baslar


# KOK NEDEN (Task 17 - hareket secici popup'i RecycleView'e gecti): eskiden
# bu testler popup icindeki her esleşen hareket icin GERCEKTEN olusturulmus
# bir Button widget'ini walk() ile arayip dogrudan tikliyordu - o zaman
# TUM eslesenler (217'ye kadar) her zaman widget agacindaydi. RecycleView
# ise (performans icin, bkz. main.py._PickerRow) SADECE O AN EKRANDA
# GORUNEN satirlar icin gercek widget kurar; listenin geri kalani sadece
# hafif "rv.data" dict'leri olarak var olur. Bu yuzden picker'la ilgili
# testler artik Button widget'lari yerine dogrudan rv.data uzerinden
# calisiyor - bu, GERCEK bir dokunmanin tetikleyecegi AYNI "on_release"
# geri cagirimini calistirdigi icin davranissal olarak birebir esdeger
# (sadece "widget agacinda arama" yerine "veri listesinde arama" oluyor).
def _find_picker_rv(popup):
    for w in popup.walk():
        if isinstance(w, RecycleView):
            return w
    return None


def picker_texts(popup):
    rv = _find_picker_rv(popup)
    return [d.get("text") for d in (rv.data if rv else [])]


def tap_picker_row(popup, text):
    """Bir hareket secici satirina 'dokunmayi' simule eder - eslesen
    rv.data ogesinin 'on_release' geri cagirimini dogrudan cagirir (gercek
    bir Button.dispatch('on_release') ile AYNI kod yolunu tetikler, bkz.
    main.py._PickerRow.on_release)."""
    rv = _find_picker_rv(popup)
    assert rv is not None, "picker RecycleView not found"
    for d in rv.data:
        if d.get("text") == text:
            d["on_release"]()
            return
    raise AssertionError(f"picker row {text!r} not found in rv.data")

print("root:", root)
print("children:", root.children)

sm = None
for w in root.walk():
    if w.__class__.__name__ == "ScreenManager":
        sm = w
        break
print("ScreenManager found:", sm)

def go(screen_name):
    sm.current = screen_name

program_screen = sm.get_screen("program")
plan_screen = sm.get_screen("plan")
# Antrenman sonu "Nasildi?" penceresi test adimlari boyunca acik kalip sonraki
# top_popup() aramalarini sasirtmasin: ask_feel'i sarmalayip her acilisi kaydediyoruz;
# ozellikle test edilmeyen adimlarda acilan pencere hemen kapatilir.
_FEEL_POPUPS_KEEP = [False]
_orig_ask_feel = program_screen.ask_feel


def _ask_feel_for_tests(session_id):
    pop = _orig_ask_feel(session_id)
    if not _FEEL_POPUPS_KEEP[0]:
        pop.dismiss(animation=False)
    return pop


program_screen.ask_feel = _ask_feel_for_tests
history_screen = sm.get_screen("history")
library_screen = sm.get_screen("library")
report_screen = sm.get_screen("report")
settings_screen = sm.get_screen("settings")


def step_program_starts_view_only():
    go("plan")
    plan_screen.on_pre_enter()
    assert plan_screen.edit_mode is False, "program should start in view-only (edit_mode False)"
    # destructive/structural controls must be ABSENT in view mode
    for txt in ("+ GÜN EKLE",):
        assert find_text(plan_screen, txt) is None, f"{txt!r} should be hidden outside edit mode"
    edit_btn = find_text(plan_screen, "DÜZENLE")
    assert edit_btn is not None, "Düzenle toggle button not found"

safe("program screen starts view-only (edit mode gate)", step_program_starts_view_only)


def step_enter_edit_mode_and_add_day():
    go("plan")
    plan_screen.render()
    edit_btn = find_text(plan_screen, "DÜZENLE")
    assert edit_btn is not None, "Düzenle button not found"
    click(edit_btn)
    assert plan_screen.edit_mode is True
    btn = find_text(plan_screen, "+ GÜN EKLE")
    assert btn is not None, "gun ekle button not found after entering edit mode"
    click(btn)

safe("enter edit mode -> add day", step_enter_edit_mode_and_add_day)


def step_add_exercise_via_picker():
    go("plan")
    plan_screen.render()
    assert plan_screen.edit_mode is True, "edit mode should persist across renders"
    btn = find_text(plan_screen, "+ Hareket")
    assert btn is not None, "+ Hareket button not found in edit mode"
    click(btn)
    Clock.tick()

safe("open exercise picker", step_add_exercise_via_picker)


def step_expanded_exercise_library_is_wired_up():
    popup = top_popup()
    assert popup is not None, "picker popup not found"
    names = core.all_exercise_names(app.state)
    assert len(names) >= 217, f"expected expanded library (>=217), got {len(names)}"
    # Machine and free-weight variants must both exist for the same movement.
    assert "Barbell Shrug" in names and "Machine Shrug" in names, \
        "expected both barbell and machine shrug variants"
    assert "Smith Machine Squat" in names or "Smith Machine Bench Press" in names, \
        "expected at least one Smith Machine variant"
    assert "Trapez" in core.MUSCLE_GROUPS, "Trapez muscle group missing"
    assert core.MUSCLE_GROUP_DEFAULTS.get("Barbell Shrug") == ["Trapez"], \
        "Barbell Shrug should map to Trapez"
    # Every row wired into the picker's RecycleView data must be a real,
    # tap-able exercise name pulled from the (now much larger) library - not
    # stale UI. (Task 17: only visible rows are ever instantiated as actual
    # Button widgets, so we check the data feeding the list, not the widget
    # tree - see tap_picker_row()/picker_texts() above.)
    assert "Barbell Shrug" in picker_texts(popup), "Barbell Shrug not wired into picker data"

    # KOK NEDEN DUZELTMESI (kullanicidan gelen GERCEK hata - "Hareketlerin
    # hiçbiri yok", ekran goruntusunde arama kutusunun altinda TEK bir
    # hareket bile gorunmuyordu): rv.data dolu olmasi TEK BASINA yeterli
    # DEGIL - screens/program.py'de rv.viewclass, rv.add_widget(rv_layout)
    # CAGRISINDAN ONCE atanmisti; viewclass bir AliasProperty ve setter'i
    # "layout_manager varsa ata" seklinde calisiyor (bkz.
    # kivy/uix/recycleview/__init__.py RecycleView._set_viewclass) -
    # layout_manager SADECE rv_layout eklenince olusuyor, o yuzden erken
    # atama SESSIZCE hicbir sey yapmiyordu ve HICBIR satir widget'i
    # kurulmuyordu (rv.data'nin kendisi dolu olsa, minimum_height/kaydirma
    # cubugu dogru hesaplansa BILE). Bu, GERCEK cihazda VE bu xvfb tabanli
    # testte AYNI sekilde ortaya cikan, ortam-bagimsiz bir sira hatasiydi.
    # Duzeltildikten sonra burada GERCEKTEN kurulan Button sayisini
    # DOGRUDAN sayarak bu hata sinifinin bir daha sessizce geri
    # gelmemesini garantiliyoruz - rv.data kontrolu tek basina bunu
    # yakalayamazdi.
    rv = _find_picker_rv(popup)
    rv_layout = rv.layout_manager
    assert rv_layout is not None, "picker RecycleView'inin bir layout_manager'i olmali"
    for _ in range(5):
        Clock.tick()
    assert len(rv_layout.children) > 0, (
        "Hareket secici RecycleView'i hicbir GERCEK satir widget'i "
        "kurmadi - rv.viewclass muhtemelen add_widget(rv_layout)'tan ONCE "
        "atanmis (bkz. bu testin ustundeki KOK NEDEN notu)")

    # close this picker without selecting, so later steps get a clean popup
    for w in list(Window.children):
        if isinstance(w, Popup):
            # animation=False: animasyonlu dismiss() widget'i Window'dan
            # ANINDA kaldirmiyor (fade animasyonu bitince kaldiriyor) - tek
            # bir Clock.tick() bunu bitirmeye yetmiyor, sonraki adimlarda
            # Window.children'da HAYALET bir popup kalip top_popup()'in
            # yanlis popup'i bulmasina sebep olabiliyordu.
            w.dismiss(animation=False)

safe("expanded exercise library (217+) wired into picker UI", step_expanded_exercise_library_is_wired_up)


def step_reopen_picker_after_library_check():
    go("plan")
    plan_screen.render()
    btn = find_text(plan_screen, "+ Hareket")
    assert btn is not None, "+ Hareket button not found in edit mode"
    click(btn)
    Clock.tick()

safe("reopen exercise picker", step_reopen_picker_after_library_check)


def step_search_filters_exercise_list():
    # NOT: picker'in kendi "‹ Geri" butonu kaldirildi (kullanici geri
    # bildirimiyle - asil ihtiyac hareket SECTIKTEN SONRA, Hedef ekraninda).
    # Bu listeyi hicbir sey secmeden kapatmak artik sadece popup'in disina
    # dokunmakla (auto_dismiss=True) oluyor - burada onu dogrudan
    # popup.dismiss() ile simule ediyoruz.
    popup = top_popup()
    assert popup is not None, "picker popup not found (search test)"
    search_widgets = [w for w in popup.walk() if isinstance(w, TextInput)]
    assert len(search_widgets) == 1, f"expected exactly one search TextInput, got {len(search_widgets)}"
    search = search_widgets[0]

    # Task 17: the filtered list lives in the picker RecycleView's `data`,
    # not as one real Button per match (see picker_texts() above) - only
    # visible rows are ever instantiated as widgets.
    before = picker_texts(popup)
    assert len(before) >= 217, f"expected full list before typing, got {len(before)}"

    search.text = "Barbell Shrug"
    Clock.tick()
    matches = [n for n in picker_texts(popup) if n == "Barbell Shrug"]
    assert matches, "typing an exact name should surface it in the filtered list"
    others = [n for n in picker_texts(popup) if n != "Barbell Shrug"]
    assert not others, f"search should filter OUT non-matching exercises, {len(others)} left over"

    search.text = "zzz-no-such-exercise-zzz"
    Clock.tick()
    assert picker_texts(popup) == [], "an unmatched query should show zero exercise rows"

    search.text = ""
    Clock.tick()
    after = picker_texts(popup)
    assert len(after) == len(before), "clearing the search box should restore the full list"

    popup.dismiss(animation=False)
    assert top_popup() is None, "dismissing (tap-outside equivalent) should close the picker without picking anything"

safe("search box filters exercise list + tap-outside closes popup", step_search_filters_exercise_list)


def step_reopen_picker_for_back_button_test():
    go("plan")
    plan_screen.render()
    btn = find_text(plan_screen, "+ Hareket")
    assert btn is not None, "+ Hareket button not found in edit mode"
    click(btn)
    Clock.tick()

safe("reopen exercise picker for Hedef back-button test", step_reopen_picker_for_back_button_test)


def step_hedef_back_button_returns_to_picker():
    # KOK NEDEN: kullanici "Geri" butonunun hareket arama listesinde degil,
    # bir hareket SECTIKTEN SONRA (Hedef ekraninda, "vazgecip baska hareket
    # seçeyim" icin) olmasi gerektigini bildirdi. Bu test, YENI bir hareket
    # secilince Hedef popup'inda "‹ Geri" oldugunu VE gercekten tekrar
    # hareket listesini actigini dogruluyor.
    popup = top_popup()
    assert popup is not None, "picker popup not found"
    items = picker_texts(popup)
    assert items, "no exercise rows in picker"
    picked_name = items[0]
    tap_picker_row(popup, picked_name)
    # Hedef popup artik dismiss()'ten bir Clock karesi SONRA aciliyor (bkz.
    # pick() icindeki Clock.schedule_once(open_next, 0)) - araya bilerek
    # sokulan kare sinirini burada Clock.tick() ile geciyoruz.
    Clock.tick()

    hedef_popup = top_popup("Hedef")
    assert hedef_popup is not None, "Hedef popup should open one Clock tick after dismiss (no search was used)"
    back_btn = find_text(hedef_popup, "‹ GERİ")
    assert back_btn is not None, "Hedef popup should show a '‹ Geri' button for a newly-picked exercise"
    click(back_btn)
    # do_back() artik on_back()'i (picker'i acan cagri) bir Clock karesi
    # sonraya erteliyor (bkz. do_back() icindeki KOK NEDEN notu).
    Clock.tick()

    reopened_picker = top_popup()
    assert reopened_picker is not None and reopened_picker.title == "Hareket Seç", \
        "clicking '‹ Geri' in Hedef should reopen the exercise picker"
    # secilen hareket program gunune KAYDEDILMEMIS olmali (sadece goz atildi)
    day = app.state["program"]["days"][0]
    assert not any(e["name"] == picked_name for e in day["exercises"]), \
        "going back without saving should not have added the exercise to the day"

    reopened_picker.dismiss(animation=False)

safe("Hedef popup's '‹ Geri' returns to the exercise picker (new-pick flow only)",
     step_hedef_back_button_returns_to_picker)


def step_actually_save_one_exercise_for_edit_test():
    # Onceki testler bilerek KAYDETMEDEN vazgecti (Geri / disariya dokunma) -
    # "varolan hareketi duzenleme" testinin calisabilmesi icin gunde
    # GERCEKTEN kayitli en az bir hareket olmasi lazim.
    go("plan")
    plan_screen.render()
    btn = find_text(plan_screen, "+ Hareket")
    assert btn is not None, "+ Hareket button not found"
    click(btn)
    Clock.tick()
    popup = top_popup()
    assert popup is not None, "picker popup not found"
    items = picker_texts(popup)
    assert items, "no exercise rows in picker"
    name_to_save = items[0]
    tap_picker_row(popup, name_to_save)
    Clock.tick()  # Hedef popup bir kare sonra acilir (bkz. KOK NEDEN 3)

    hedef_popup = top_popup("Hedef")
    assert hedef_popup is not None, "Hedef popup not found"
    save_btn = find_text(hedef_popup, "KAYDET")
    assert save_btn is not None, "Kaydet button not found"
    click(save_btn)

    day = app.state["program"]["days"][0]
    assert any(e["name"] == name_to_save for e in day["exercises"]), \
        "exercise should now be actually saved in the day"

safe("actually save a picked exercise (setup for edit-existing test)",
     step_actually_save_one_exercise_for_edit_test)


def step_editing_existing_exercise_has_no_back_button():
    # KOK NEDEN: gundeki VAROLAN bir harekete dokunup hedefini duzenlerken
    # donulecek bir "onceki liste ekrani" yok - orada "‹ Geri" GORUNMEMELI.
    go("plan")
    plan_screen.render()
    day = app.state["program"]["days"][0]
    assert day["exercises"], "expected at least one exercise already in the day to edit"
    existing_name = day["exercises"][0]["name"]
    # NOT: find_text() burada da (arama kutusu vakasindaki gibi) yanlis
    # widget'i buluyor - satirin kendisi (ClickableRow, on_release burada
    # bagli) bir .text ozelligine sahip degil, ama icindeki isim Label'i
    # var VE onun .text'i eslesiyor. Label'a tiklamak (on_press yok)
    # KeyError verir - asil tiklanmasi gereken, Label'in EBEVEYNI olan satir.
    name_lbl = find_text(plan_screen, existing_name)
    assert name_lbl is not None, f"row label for existing exercise {existing_name!r} not found"
    row_btn = name_lbl.parent
    assert row_btn is not None
    click(row_btn)

    hedef_popup = top_popup("Hedef")
    assert hedef_popup is not None, "Hedef popup should open when editing an existing exercise"
    back_btn = find_text(hedef_popup, "‹ GERİ")
    assert back_btn is None, "editing an EXISTING exercise's target should NOT show a '‹ Geri' button"
    hedef_popup.dismiss(animation=False)

safe("editing an existing exercise's target has no '‹ Geri' button",
     step_editing_existing_exercise_has_no_back_button)


def step_reopen_picker_after_search_test():
    go("plan")
    plan_screen.render()
    btn = find_text(plan_screen, "+ Hareket")
    assert btn is not None, "+ Hareket button not found in edit mode"
    click(btn)
    Clock.tick()

safe("reopen exercise picker after search test", step_reopen_picker_after_search_test)


def step_picking_via_focused_search_waits_for_window_resize():
    # KOK NEDEN testi (v2 - sabit sureli bekleme YETERSIZ CIKTI, kullanici
    # ayni kaymayi tekrar bildirdi): arama kutusu odaktayken (klavye acik
    # varsayimiyla) bir sonuca dokununca, Hedef popup'i pencere GERCEKTEN
    # eski (klavyesiz) yuksekligine DONENE KADAR acilmamali - sabit bir
    # sure tahmin etmek yerine Window.on_resize event'i bekleniyor artik.
    # Burada Window.size'i ELLE kucultup buyuterek klavyenin
    # acilip/kapanmasini simule ediyoruz (xvfb ortaminda gercek IME yok).
    popup = top_popup()
    assert popup is not None, "picker popup not found"
    search_widgets = [w for w in popup.walk() if isinstance(w, TextInput)]
    assert len(search_widgets) == 1
    search = search_widgets[0]
    search.text = "Ab Wheel Rollout"
    Clock.tick()
    search.focus = True  # klavye acikmis gibi davran

    full_w, full_h = Window.size
    Window.size = (full_w, full_h - 300)  # "klavye acildi, pencere kucüldu"

    # Task 17: picker satirlari artik rv.data uzerinden - tap_picker_row()
    # gercek bir dokunmanin tetikleyecegi AYNI on_release callback'ini
    # cagirir (bkz. bu dosyanin basindaki tap_picker_row() notu).
    assert "Ab Wheel Rollout" in picker_texts(popup), "expected exact-match exercise row"
    tap_picker_row(popup, "Ab Wheel Rollout")

    # Picker popup'i ANINDA kapanmali (animasyonsuz).
    assert top_popup() is popup or top_popup() is None
    Clock.tick()
    still_no_hedef = top_popup("Hedef")
    assert still_no_hedef is None, \
        "pencere HALA kucukken (klavye 'acik') Hedef popup'i acilmamali"

    # Klavye "kapanmis" gibi pencereyi eski boyutuna geri getiriyoruz - bu,
    # gercek cihazda Android'in adjustResize ile yaptigi seyin (klavye
    # kapaninca pencerenin eski boyutuna donmesinin) simulasyonu. Bu,
    # Window.on_resize event'ini tetiklemeli ve KOD BUNU YAKALAYIP Hedef
    # popup'ini simdi acmali - sabit bir sure BEKLEMEDEN.
    Window.size = (full_w, full_h)
    # on_resize_cb senkron tetiklenir ama artik on_pick'i dogrudan degil
    # Clock.schedule_once(open_next, 0) ile bir kare SONRA cagiriyor (bkz.
    # pick() icindeki KOK NEDEN 3 notu) - o kareyi burada geciyoruz.
    Clock.tick()
    hedef_popup = top_popup("Hedef")
    assert hedef_popup is not None, \
        "pencere eski (klavyesiz) yuksekligine donunce Hedef popup'i bir kare sonra (resize event'iyle) acilmis olmali"
    hedef_popup.dismiss(animation=False)  # secmeden temizle

safe("picking via a focused search box waits for the real window resize (not a fixed delay)",
     step_picking_via_focused_search_waits_for_window_resize)


def step_picking_via_focused_search_has_safety_net_timeout():
    # Eger resize event HIC gelmezse (bazi cihaz/durumlarda olabilir),
    # sonsuza kadar beklemek yerine 1.5sn'lik bir guvenlik agi devreye
    # girip Hedef popup'ini yine de acmali.
    go("plan")
    plan_screen.render()
    btn = find_text(plan_screen, "+ Hareket")
    assert btn is not None
    click(btn)
    Clock.tick()
    popup = top_popup()
    assert popup is not None
    search_widgets = [w for w in popup.walk() if isinstance(w, TextInput)]
    assert len(search_widgets) == 1
    search = search_widgets[0]
    search.text = "Arnold Press"
    Clock.tick()
    search.focus = True

    full_w, full_h = Window.size
    Window.size = (full_w, full_h - 300)  # klavye "acik" kalsin, hic kapanmayacak

    assert "Arnold Press" in picker_texts(popup)
    tap_picker_row(popup, "Arnold Press")
    Clock.tick()
    assert top_popup("Hedef") is None, "resize gelmeden hemen acilmamali"

    time.sleep(1.6)
    Clock.tick()
    # guvenlik agi (proceed) artik on_pick'i dogrudan degil
    # Clock.schedule_once(open_next, 0) ile bir kare SONRA cagiriyor - o
    # kareyi burada geciyoruz.
    Clock.tick()
    hedef_popup = top_popup("Hedef")
    assert hedef_popup is not None, \
        "resize event hic gelmese bile guvenlik agi (1.5sn) sonunda Hedef acilmis olmali"
    hedef_popup.dismiss(animation=False)
    Window.size = (full_w, full_h)  # sonraki testler icin pencereyi duzelt

safe("safety-net timeout opens Hedef even if the resize event never fires",
     step_picking_via_focused_search_has_safety_net_timeout)


def step_reopen_picker_after_focused_search_test():
    go("plan")
    plan_screen.render()
    btn = find_text(plan_screen, "+ Hareket")
    assert btn is not None, "+ Hareket button not found in edit mode"
    click(btn)
    Clock.tick()

safe("reopen exercise picker after focused-search test", step_reopen_picker_after_focused_search_test)


def step_pick_first_exercise_and_open_target_editor():
    popup = top_popup()
    assert popup is not None, "picker popup not found"
    names = core.all_exercise_names(app.state)
    first_name = sorted(names)[0]
    assert first_name in picker_texts(popup), f"exercise row {first_name!r} not found"
    tap_picker_row(popup, first_name)
    # Hedef popup artik bir Clock karesi sonra aciliyor (bkz. KOK NEDEN 3).
    Clock.tick()

safe("pick exercise -> open target editor", step_pick_first_exercise_and_open_target_editor)


def step_use_steppers_in_target_editor_and_save():
    popup = top_popup("Hedef")
    assert popup is not None, "Hedef popup not found"
    # Temel alanlar (set, tekrar min/max, agirlik) onde; digerleri "Diger ayarlar"da
    assert len(find_all_text(popup, "+")) == 4, "ilk acilista sadece 4 temel sayac olmali"
    click(find_text(popup, "DİĞER AYARLAR"))
    plus_buttons = find_all_text(popup, "+")
    minus_buttons = [w for w in popup.walk() if hasattr(w, "text") and w.text in ("−", "-")]
    # Set, tekrar min, tekrar max, agirlik, artis adimi, dinlenme (RIR kaldirildi)
    assert len(plus_buttons) == 6, f"expected 6 plus buttons, got {len(plus_buttons)}"
    assert len(minus_buttons) == 6, f"expected 6 minus buttons, got {len(minus_buttons)}"
    for b in plus_buttons:
        click(b); click(b)
    b = plus_buttons[0]
    b.dispatch("on_press")
    for _ in range(3):
        Clock.tick()
    b.dispatch("on_release")
    for b in minus_buttons:
        click(b)
    save_btn = find_text(popup, "KAYDET")
    assert save_btn is not None, "Kaydet button not found"
    click(save_btn)

safe("use +/- steppers in Hedef popup + save", step_use_steppers_in_target_editor_and_save)


def step_view_mode_hides_edit_controls_for_exercise_row():
    go("plan")
    plan_screen.edit_mode = False
    plan_screen.render()
    assert find_text(plan_screen, "+ Hareket") is None
    assert find_text(plan_screen, "Kopya") is None
    # BAŞLA must still be visible (view mode is not a dead end)
    assert find_text(plan_screen, "BAŞLA") is not None

safe("view mode hides edit-only controls, keeps BAŞLA", step_view_mode_hides_edit_controls_for_exercise_row)


def step_start_session():
    go("plan")
    plan_screen.render()
    start_btn = find_text(plan_screen, "BAŞLA")
    assert start_btn is not None, "BAŞLA button not found"
    click(start_btn)
    program_screen.render()

safe("start session", step_start_session)


def step_add_set_via_stepper():
    go("program")
    plus_buttons = find_all_text(program_screen, "+")
    assert len(plus_buttons) >= 2, f"expected >=2 plus buttons in active session, got {len(plus_buttons)}"
    for b in plus_buttons[:2]:
        for _ in range(3):
            click(b)
    add_set_btn = find_text(program_screen, "+ SETİ EKLE")
    assert add_set_btn is not None, "+ Seti Ekle button not found"
    click(add_set_btn)

safe("log a set via +/- steppers", step_add_set_via_stepper)


def step_remove_set():
    go("program")
    rm_buttons = find_all_text(program_screen, "×")
    assert rm_buttons, "no remove (x) buttons found"
    click(rm_buttons[-1])

safe("remove a set", step_remove_set)


def step_add_adhoc_exercise_during_session():
    go("program")
    btn = find_text(program_screen, "+ HAREKET EKLE")
    assert btn is not None, "+ HAREKET EKLE not found"
    click(btn)
    Clock.tick()
    popup = top_popup("Hareket Ekle")
    assert popup is not None, "Hareket Ekle popup not found"
    names = core.all_exercise_names(app.state)
    other_name = sorted(names)[1]
    assert other_name in picker_texts(popup), f"row for {other_name!r} not found"
    tap_picker_row(popup, other_name)

safe("add adhoc exercise during session", step_add_adhoc_exercise_during_session)


def step_remove_exercise_requires_confirm():
    go("program")
    program_screen.render()
    rm_ex_buttons = find_all_text(program_screen, "×")
    assert rm_ex_buttons, "no exercise-remove (x) buttons found"
    before = len(app.state["activeSession"]["exercises"])
    click(rm_ex_buttons[0])  # should only OPEN a confirm popup, not remove yet
    after_click = len(app.state["activeSession"]["exercises"])
    assert after_click == before, "exercise was removed WITHOUT confirmation (regression)"
    popup = top_popup("Hareketi Çıkar")
    assert popup is not None, "confirm popup for exercise removal not found"
    vazgec = find_text(popup, "VAZGEÇ")
    assert vazgec is not None
    click(vazgec)  # cancel -> nothing removed
    assert len(app.state["activeSession"]["exercises"]) == before, "cancel should not remove the exercise"
    # now really confirm removal
    click(rm_ex_buttons[0])
    popup = top_popup("Hareketi Çıkar")
    assert popup is not None
    evet = find_text(popup, "EVET, ÇIKAR")
    assert evet is not None, "confirm (Evet, Çıkar) button not found"
    click(evet)
    assert len(app.state["activeSession"]["exercises"]) == before - 1, "exercise should be removed after confirming"

safe("removing an exercise mid-session requires confirmation", step_remove_exercise_requires_confirm)


def step_discard_session_requires_confirm():
    go("program")
    program_screen.render()
    discard_btn = find_text(program_screen, "Antrenmanı sil")
    assert discard_btn is not None, "Antrenmanı Sil button not found"
    assert app.state["activeSession"] is not None
    click(discard_btn)  # should only open a confirm popup
    assert app.state["activeSession"] is not None, "session was discarded WITHOUT confirmation (regression)"
    popup = top_popup("Antrenmanı Sil")
    assert popup is not None, "confirm popup for discard not found"
    vazgec = find_text(popup, "VAZGEÇ")
    click(vazgec)
    assert app.state["activeSession"] is not None, "cancel should not discard the session"
    # now really confirm discard
    click(discard_btn)
    popup = top_popup("Antrenmanı Sil")
    assert popup is not None
    evet = find_text(popup, "EVET, SİL")
    assert evet is not None
    click(evet)
    assert app.state["activeSession"] is None, "session should be discarded after confirming"

safe("discarding the active session requires confirmation", step_discard_session_requires_confirm)


def step_start_and_finish_session_normally():
    go("program")
    program_screen.render()
    start_btn = (find_text(program_screen, "ANTRENMANI BAŞLAT")
                 or find_text(program_screen, "SERBEST ANTRENMAN"))
    assert start_btn is not None
    click(start_btn)
    program_screen.render()
    finish_btn = find_text(program_screen, "ANTRENMANI BİTİR")
    assert finish_btn is not None, "finish button not found"
    n_before = len(app.state["history"])

    # Hic calisma seti yokken: onay popup'i cikar, onaylansa bile gecmise bos
    # kayit DUSMEZ (eskiden "KAYDEDILDI" deyip bos kayit ekliyordu).
    click(finish_btn)
    popup = top_popup("Antrenmanı Bitir")
    assert popup is not None, "bos antrenman icin onay popup'i acilmadi"
    click(find_text(popup, "EVET, KAPAT", exact=False))
    assert app.state["activeSession"] is None
    assert len(app.state["history"]) == n_before, "bos antrenman gecmise kaydedilmemeli"

    # Gercek bir calisma seti varken: onaysiz dogrudan kaydedilir.
    program_screen.render()
    click(find_text(program_screen, "ANTRENMANI BAŞLAT")
          or find_text(program_screen, "SERBEST ANTRENMAN"))
    core.add_set(app.state, 0, 60, 8) if app.state["activeSession"]["exercises"] else None
    if not app.state["activeSession"]["exercises"]:
        core.add_exercise_to_session(app.state, "Squat")
        core.add_set(app.state, 0, 60, 8)
    program_screen.render()
    click(find_text(program_screen, "ANTRENMANI BİTİR"))
    assert app.state["activeSession"] is None
    assert len(app.state["history"]) == n_before + 1, "finished session should land in history"

safe("start and finish a session normally", step_start_and_finish_session_normally)


def step_visit_other_screens():
    for name, screen in (("history", history_screen), ("library", library_screen),
                          ("report", report_screen), ("settings", settings_screen)):
        go(name)
        screen.on_pre_enter()

safe("visit history/library/report/settings screens", step_visit_other_screens)


def step_history_screen_uses_recycleview_and_shows_all_sessions():
    # UX incelemesi (kullanicidan gelen istek - "Gecmis ekrani hic
    # sayfalanmiyor/virtualize edilmiyor"): bkz. shared._HistorySessionRow
    # ve history_card_height() - burada GERCEKTEN bir RecycleView
    # kullanildigini, BIRDEN FAZLA oturumun (farkli hareket sayilariyla,
    # yani farkli yukseklikte) dogru sekilde temsil edildigini ve silme
    # akisinin (confirm popup -> onayla -> state'ten cikar) hala eskisi
    # gibi calistigini dogruluyoruz.
    from kivy.uix.recycleview import RecycleView
    from kivy.metrics import dp
    from shared import history_card_height

    app.state["history"] = [
        {"id": "h1", "startedAt": 1000, "dayId": None, "dayName": "Test Günü A",
         "isDeload": False, "note": "",
         "exercises": [{"name": "Squat", "targetWeight": 90,
                         "sets": [{"weight": 100, "reps": 5, "isWarmup": False}]}]},
        {"id": "h2", "startedAt": 2000, "dayId": None, "dayName": "Test Günü B",
         "isDeload": False, "note": "",
         "exercises": [
             {"name": "Bench Press", "sets": [{"weight": 60, "reps": 8, "isWarmup": False}]},
             {"name": "Row", "sets": [{"weight": 50, "reps": 10, "isWarmup": False}]},
         ]},
    ]
    go("history")
    history_screen.on_pre_enter()

    # NOT (bkz. _find_picker_rv/tap_picker_row'daki AYNI desen yukarida):
    # RecycleView SADECE o an EKRANDA GORUNEN satirlar icin gercek widget
    # kurar - listenin geri kalani icin dogrudan rv.data uzerinden (asil
    # veri kaynagi) dogruluyoruz, bu ayri bir gecerlilik sebebi (sadece
    # gorunen satirlarin GERCEK widget olmasi zaten TASARIM geregi).
    rvs = [w for w in history_screen.walk() if isinstance(w, RecycleView)]
    assert len(rvs) == 1, "Gecmis ekraninda tam olarak bir RecycleView olmali"
    rv = rvs[0]
    assert len(rv.data) == 2, "rv.data iki oturumu da icermeli"
    h1_exercises = app.state["history"][0]["exercises"]
    h2_exercises = app.state["history"][1]["exercises"]
    by_id = {d["session"]["id"]: d for d in rv.data}
    assert by_id["h1"]["height"] == history_card_height(h1_exercises), (
        "1 hareketli (hedefli) oturumun yuksekligi yanlis hesaplandi")
    assert by_id["h2"]["height"] == history_card_height(h2_exercises), (
        "2 hareketli (hedefsiz) oturumun yuksekligi yanlis hesaplandi")
    assert [d["session"]["id"] for d in rv.data] == ["h2", "h1"], "en yeni antrenman en ustte olmali"
    # dokununca ayrinti acilir/kapanir ve yukseklik ona gore guncellenir
    history_screen.toggle_session("h1")
    by_id = {d["session"]["id"]: d for d in rv.data}
    assert by_id["h1"]["expanded"] is True
    assert by_id["h1"]["height"] == history_card_height(h1_exercises, True) > history_card_height(h1_exercises)
    history_screen.toggle_session("h1")
    assert {d["session"]["id"]: d for d in rv.data}["h1"]["expanded"] is False
    # KOK NEDEN DUZELTMESI (kullanicidan gelen ekran goruntusu - Gecmis
    # ekraninda yazilarin ust uste bindigi/"bozuk" gorundugu bulgu):
    # hedefli bir hareket, hedefsiz olandan dp(21) daha fazla yer kaplar
    # (ekstra karsilastirma alt satiri yuzunden) - eskiden bu fark
    # history_card_height()'te HESABA KATILMIYORDU, yani hedefli
    # oturumlarin GERCEK yuksekligi RecycleView'e SOYLENENDEN fazlaydi ve
    # icerik bir SONRAKI satirin uzerine tasiyordu. Burada bu farki
    # dogrudan dogruluyoruz.
    assert history_card_height(h1_exercises, True) > history_card_height([{"name": "Squat", "sets": []}], True), (
        "hedefli bir hareketin yuksekligi, hedefsiz olandan BUYUK olmali "
        "(ekstra karsilastirma satiri icin) - aksi halde Gecmis "
        "ekraninda icerik bir sonraki satirin uzerine tasar")
    assert by_id["h1"]["session"]["exercises"][0]["name"] == "Squat"
    assert by_id["h2"]["session"]["exercises"][0]["name"] == "Bench Press"

    # KOK NEDEN DUZELTMESI (kullanicidan gelen GERCEK hata - Hareket Seç
    # popup'i tamamen bosti): daha once burada "RecycleView bu test
    # ortaminda gercek satir widget'i hic kurmayabilir, bu KODUN degil
    # ORTAMIN sinirlamasidir" yaziyordu - bu YANLIS bir teshisti. Gercek
    # sebep, screens/program.py ve screens/history.py'de rv.viewclass'in
    # rv.add_widget(rv_layout)'tan ONCE atanmasiydi: viewclass bir
    # AliasProperty ve setter'i "layout_manager varsa ata" seklinde
    # calisiyor (bkz. kivy/uix/recycleview/__init__.py) - layout_manager
    # SADECE rv_layout eklenince olusuyor, o yuzden erken atama SESSIZCE
    # hicbir sey yapmiyordu ve GERCEK cihazda da (bu test ortaminda da)
    # HICBIR satir widget'i kurulmuyordu. Duzeltildikten sonra artik
    # GERCEKTEN kurulan widget sayisini burada DOGRUDAN sayarak bu hata
    # sinifinin bir daha sessizce geri gelmemesini garantiliyoruz.
    rv_layout = rv.layout_manager
    assert rv_layout is not None, "RecycleView'in bir layout_manager'i olmali"
    for _ in range(5):
        Clock.tick()
    assert len(rv_layout.children) > 0, (
        "Gecmis RecycleView'i hicbir GERCEK satir widget'i kurmadi - "
        "rv.viewclass muhtemelen add_widget(rv_layout)'tan ONCE atanmis "
        "(bkz. bu testin ustundeki KOK NEDEN notu)")
    # KOK NEDEN DUZELTMESI (kullanicidan gelen ekran goruntusu - Gecmis
    # ekraninda metinlerin cok DAR bir seride tek harf tek harf alt alta
    # sikisip "bozuk" gorundugu bulgu): RecycleBoxLayout'un
    # default_size_hint'i acikca (1, None) verilmezse Kivy'nin VARSAYILANI
    # (None, None) kullanilir ve satirlar genel widget varsayilanina
    # (100px) DUSER - metinler de o dar genislige sigdirilmaya calisilirken
    # harf harf sarar. Burada gercekten kurulan satir widget'inin
    # genisliginin RecycleView'in (dolayisiyla ekranin) genisligine yakin
    # oldugunu, 100px gibi sabit bir varsayilanda TAKILI KALMADIGINI
    # dogrudan dogruluyoruz.
    first_row = rv_layout.children[0]
    assert first_row.width > dp(200), (
        f"Gecmis satiri cok dar ({first_row.width}px) - RecycleBoxLayout'un "
        f"default_size_hint'i muhtemelen (1, None) degil, bu da metinlerin "
        f"harf harf sarmasina/'bozuk' gorunmesine yol acar (bkz. bu testin "
        f"ustundeki KOK NEDEN notu, screens/history.py)")

    # Silme akisi: "on_delete" geri cagirimini dogrudan cagiriyoruz - bu,
    # gercek bir Button.dispatch('on_release') ile AYNI kod yolu
    # (shared._HistorySessionRow._build_content'teki del_btn.bind ile
    # BIREBIR ayni callback).
    next(d for d in rv.data if d["session"]["id"] == "h1")["on_delete"]()
    popup = top_popup("Antrenmanı Sil")
    assert popup is not None, "silme onay popup'i acilmadi"
    evet_btn = find_text(popup, "EVET, SİL", exact=False)
    assert evet_btn is not None, "onay popup'inda 'Evet, Sil' butonu bulunamadi"
    click(evet_btn)
    assert len(app.state["history"]) == 1, "onaylaninca tam olarak bir oturum silinmeli"
    assert app.state["history"][0]["id"] == "h2", "yanlis oturum silinmis (h1 silinmeliydi)"

safe("history screen uses RecycleView and shows all sessions correctly",
     step_history_screen_uses_recycleview_and_shows_all_sessions)


def step_library_search_filters_exercises():
    # UX incelemesi (kullanicidan gelen istek - "Hareketler ekraninda
    # arama/filtre yok"): arama kutusuna yazinca listenin GERCEKTEN
    # filtrelendigini, bos sonuc mesajinin gorundugunu ve metni silince
    # tam listenin geri geldigini dogrula.
    from kivy.uix.textinput import TextInput

    app.state["history"] = [
        {"id": "lib1", "startedAt": 1000, "dayId": None, "dayName": None,
         "isDeload": False, "note": "",
         "exercises": [{"name": "Overhead Press", "sets": [{"weight": 40, "reps": 6, "isWarmup": False}]}]},
        {"id": "lib2", "startedAt": 2000, "dayId": None, "dayName": None,
         "isDeload": False, "note": "",
         "exercises": [{"name": "Deadlift", "sets": [{"weight": 140, "reps": 3, "isWarmup": False}]}]},
    ]
    go("library")
    library_screen.on_pre_enter()

    search_boxes = [w for w in library_screen.walk() if isinstance(w, TextInput)]
    assert len(search_boxes) == 1, "Hareketler ekraninda tam olarak bir arama kutusu olmali"
    box = search_boxes[0]

    assert find_text(library_screen, "Overhead Press", exact=False) is not None
    assert find_text(library_screen, "Deadlift", exact=False) is not None

    box.text = "dead"
    assert find_text(library_screen, "Deadlift", exact=False) is not None
    assert find_text(library_screen, "Overhead Press", exact=False) is None, \
        "arama filtrelemeli - eslesmeyen hareket kaybolmali"

    box.text = "eslesmeyen-bir-sey-xyz"
    assert find_text(library_screen, "Aramanla eşleşen hareket yok.", exact=True) is not None, \
        "bos sonuc mesaji gorunmuyor"

    box.text = ""
    assert find_text(library_screen, "Overhead Press", exact=False) is not None
    assert find_text(library_screen, "Deadlift", exact=False) is not None

safe("library screen search box filters exercise list", step_library_search_filters_exercises)


def step_report_screen_shows_weekly_trend_chart():
    # UX incelemesi (kullanicidan gelen istek): Rapor ekrani ONCEDEN sadece
    # mevcut haftanin sayilarini gosteriyordu - core.weekly_tonnage_trend +
    # shared.WeeklyBarChart ile eklenen "SON 8 HAFTA" grafiginin GERCEKTEN
    # render edildigini dogrula (widget agacinda basligi ve 8 hafta-etiketi
    # hucresini ara).
    from shared import WeeklyBarChart
    go("report")
    report_screen.on_pre_enter()
    report_screen.set_tab("volume")
    title = find_text(report_screen, "SON 8 HAFTA · TONAJ", exact=True)
    assert title is not None, "Rapor ekraninda haftalik trend grafiginin basligi bulunamadi"
    charts = [w for w in report_screen.walk() if isinstance(w, WeeklyBarChart)]
    assert len(charts) == 1, "Rapor ekraninda tam olarak bir WeeklyBarChart olmali"
    assert len(charts[0].children) == 8, "grafik 8 haftalik hucre icermeli"

safe("report screen shows the weekly tonnage trend chart", step_report_screen_shows_weekly_trend_chart)


def step_hardware_back_button_returns_to_program_tab():
    # KOK NEDEN: Android'in fiziksel/gesture geri tusu ONCEDEN "program"
    # disindaki bir sekmedeyken dogrudan UYGULAMAYI KAPATIYORDU (Kivy'nin
    # acik Popup yokken varsayilan davranisi budur). Simdi RootWidget bunu
    # yakalayip once "program" sekmesine donduruyor (return True = tuketildi,
    # uygulama kapanmiyor), "program" sekmesindeyken ise varsayilan
    # davranisa (return False = uygulamadan cik) izin veriyor.
    go("history")
    assert sm.current == "history"
    consumed = root._on_keyboard(Window, 27)
    assert consumed is True, "gecmis sekmesindeyken geri tusu tuketilmeli (uygulama kapanmamali)"
    assert sm.current == "program", "geri tusu once program sekmesine donmeli"

    consumed_again = root._on_keyboard(Window, 27)
    assert consumed_again is False, \
        "zaten program sekmesindeyken geri tusu tuketilmemeli (Android'in normal 'uygulamadan cik' davranisi calismali)"

safe("hardware back button returns to program tab first", step_hardware_back_button_returns_to_program_tab)


def step_toast_queue_does_not_overwrite_pending_messages():
    # KOK NEDEN: art arda iki toast (orn. iki ayri harekette ust uste PR)
    # gelince ikincisi birincinin ustune yazip birincisini kullaniciya hic
    # gosterilmeden kaybettiriyordu - artik bir kuyrukta birikip sirayla
    # gosteriliyorlar.
    root._toast_queue.clear()
    root.toast_label.opacity = 0
    root.show_toast("Birinci mesaj")
    assert root._toast_queue == ["Birinci mesaj"]
    assert root.toast_label.text == "Birinci mesaj"
    assert root.toast_label.opacity == 1

    root.show_toast("İkinci mesaj")
    assert root._toast_queue == ["Birinci mesaj", "İkinci mesaj"], \
        "ikinci mesaj kuyruga eklenmeli, birinciyi silmemeli"
    assert root.toast_label.text == "Birinci mesaj", \
        "ikinci mesaj gelince ekrandaki BIRINCI mesaj degismemeli"

    # KOK NEDEN (bu testte gozlemlenen flaky basarisizlik): _advance_toast_queue
    # bir sonraki toast'i Clock.schedule_once(self._show_next_toast, 0.3) ile
    # 0.3s SONRA gostermek uzere zamanliyor - test bunu once sabit bir sure
    # (0.31s, sonra 0.5s) uyuyup Clock.tick() cagirarak "simule" etmeye
    # calisiyordu. Ama Kivy'nin Clock'u dt'yi GERCEK duvar saatine gore, EN
    # SON tick() cagrisindan bu yana gecen sureyle hesapliyor - bu smoke
    # testinin GERISINDE, bu adimdan cok once, baska adimlarda (orn.
    # time.sleep(1.6) kullanan toast-suresi testi) Clock.tick() cagrilmadan
    # gecen gercek sureler BIRIKIYOR. Sonuc: bu adimdaki ILK Clock.tick()
    # cagrisi bazen (ortamin hizina/yukune bagli olarak degisken sekilde)
    # tek basina hem 0.3s'lik hem de "bir sonraki" 1.6s'lik zamanlanmis geri
    # cagirmayi ayni anda ateşleyebiliyordu - kuyruk beklenenden erken
    # BOŞALIYORDU (assert root._toast_queue == ["İkinci mesaj"] rastgele
    # basarisiz oluyordu). Gercek zamana (sleep/tick) bagli kalmak yerine,
    # 0.3s'lik zamanlayicinin SÜRESİ DOLDUĞUNDA calisacak fonksiyonu
    # (_show_next_toast) DOGRUDAN cagirarak ayni davranisi (kuyruktaki
    # sonraki mesajin gosterilmesi, kuyrugun degismesi) sifir zamanlama
    # belirsizligiyle dogruluyoruz.
    root._advance_toast_queue()  # birincinin suresi doldu -> kuyruktan cikar, 0.3s sonrasi icin zamanlar
    assert root._toast_queue == ["İkinci mesaj"], \
        "birinci mesaj kuyruktan cikmali, ikincisi kuyrukta beklemeli"
    root._show_next_toast()  # 0.3s'lik zamanlayicinin SÜRESİ DOLDUĞUNDA calisacak olan
    assert root.toast_label.text == "İkinci mesaj", "sirada bekleyen ikinci mesaj simdi gosterilmeli"
    assert root._toast_queue == ["İkinci mesaj"]

    root._advance_toast_queue()
    assert root._toast_queue == [], "kuyruk sonunda bos kalmali"

safe("toast queue shows messages in order without overwriting", step_toast_queue_does_not_overwrite_pending_messages)


def step_settings_shows_build_stamp():
    # KOK NEDEN: APP_VERSION hicbir zaman degismiyordu, kullanici hangi
    # APK'nin telefonunda kurulu oldugunu dogrulayamiyordu. Ayarlar >
    # Hakkinda'da artik bir "Build: ..." satiri olmali (CI disinda,
    # bu testte oldugu gibi, placeholder olarak gorunur - o da kabul).
    go("settings")
    settings_screen.on_pre_enter()
    build_lbl = find_text(settings_screen, main.BUILD_STAMP, exact=False)
    assert build_lbl is not None, "Ayarlar ekraninda 'Build: ...' satiri bulunamadi"

safe("settings screen shows a build stamp", step_settings_shows_build_stamp)


def step_font_scale_setting_persists_and_applies():
    # Task 21 - yazi tipi boyutu ayari: Ayarlar > "Büyük" secilince
    # app.state["settings"]["fontScale"] guncellenmeli, kalici olarak
    # kaydedilmeli (app.save() cagrilmali) VE shared.sp_() bir SONRAKI
    # cagrisinda bu yeni degeri yansitmali (bkz. shared.font_scale()
    # deki "weight_unit() ile ayni desen" notu - ayri bir global/cache
    # yok, her seferinde app.state'ten canli okunuyor).
    from shared import sp_, tr_upper
    import kivy.metrics as kivy_metrics

    go("settings")
    settings_screen.on_pre_enter()

    normal_sp16 = sp_(16)

    # styled_button() gorunen metni tr_upper() ile BUYUK harfe cevirir
    # (bkz. o fonksiyondaki not) - button.text "Büyük" degil "BÜYÜK" olur.
    buyuk_btn = find_text(settings_screen, tr_upper("Büyük"), exact=True)
    assert buyuk_btn is not None, "Ayarlar ekraninda 'Büyük' yazi boyutu butonu bulunamadi"
    click(buyuk_btn)

    assert app.state["settings"]["fontScale"] == 1.2, \
        "Büyük secilince fontScale 1.2 olarak kaydedilmeli"
    # app.save() gercekte debounce edilmis (0.5s sonra, ayri bir thread'de
    # yazan) bir Clock.schedule_once - bkz. TonajApp.save()'deki KOK NEDEN
    # notu. Testte gercek 0.5s+thread beklemek yerine, o zamanlayici
    # ateslendiginde calisacak olan _flush_save()'i DOGRUDAN cagirip ayni
    # yazmayi senkron/deterministik olarak tetikliyoruz.
    if app._save_pending is not None:
        app._save_pending.cancel()
    app._flush_save()
    # _flush_save() asil dosya yazmasini AYRI BIR THREAD'e devrediyor (bkz.
    # oradaki KOK NEDEN notu) - yani cagirdiktan hemen sonra dosya HENUZ
    # yazilmamis olabilir. Sabit bir sleep yerine, kisa araliklarla dosyayi
    # okuyup beklenen degeri gorene kadar (ya da makul bir sure sonra
    # pes edip asagidaki assert'in patlamasina izin vererek) bekliyoruz.
    for _ in range(50):
        try:
            _probe, _n, _r = core.load_state(main.get_data_path())
            if _probe.get("settings", {}).get("fontScale") == 1.2:
                break
        except Exception:
            pass
        time.sleep(0.05)

    buyuk_sp16 = sp_(16)
    assert buyuk_sp16 > normal_sp16, \
        "fontScale buyuyunce sp_() de daha buyuk bir piksel degeri dondurmeli"
    assert abs(buyuk_sp16 - kivy_metrics.sp(16) * 1.2) < 0.01

    # Ekran gercekten yeniden render edildi mi (secili buton artik
    # vurgulanmis mi) - on_pre_enter zaten render() cagiriyor, click()
    # de set_font_scale() icinde self.render() cagiriyor, yeni bir
    # on_pre_enter'a gerek yok.
    buyuk_btn_after = find_text(settings_screen, tr_upper("Büyük"), exact=True)
    assert buyuk_btn_after is not None

    # Kaydin GERCEKTEN kalici oldugunu (sadece bellekte degil) dogrula -
    # core.load_state ile diskten TEKRAR oku.
    saved, _is_new, _recovered = core.load_state(main.get_data_path())
    assert saved["settings"]["fontScale"] == 1.2, \
        "fontScale diske kaydedilmemis (app.save() calismamis olabilir)"

    # Sonraki testleri etkilememesi icin Normal'a geri don.
    normal_btn = find_text(settings_screen, tr_upper("Normal"), exact=True)
    assert normal_btn is not None
    click(normal_btn)
    assert app.state["settings"]["fontScale"] == 1.0
    assert abs(sp_(16) - normal_sp16) < 0.01, "Normal'a donunce eski sp_() degerine donmeli"

safe("settings: font-size (yazı tipi boyutu) setting persists and applies to sp_()",
     step_font_scale_setting_persists_and_applies)


def step_delete_day():
    go("plan")
    plan_screen.edit_mode = True
    plan_screen.render()
    days = app.state["program"]["days"]
    if days:
        program_screen.confirm_delete_day(days[0]["id"])
        popup = top_popup("Günü Sil")
        assert popup is not None
        yes_btn = find_text(popup, "EVET, SİL")
        assert yes_btn is not None, "Evet Sil button not found"
        click(yes_btn)

safe("delete day flow", step_delete_day)


def step_reorder_day_exercises_via_up_down():
    # UX (kullanicidan gelen istek - "eklediğim hareketlerin yerlerini
    # nasıl değiştirebilirim"): gun-seviyesindeki ↑/↓ ile AYNI ekranda,
    # AYNI metinli ("↑"/"↓") butonlar bulundugu icin find_text() TUM
    # ekranda ilk esleseni (gun basligindaki oku) bulurdu - bu yuzden
    # aramayi SADECE ilgili hareketin kendi satirina (label'in .parent'i)
    # DARALTIYORUZ, boylece hangi hareketin oku tiklandigi belirsiz olmuyor.
    go("plan")
    state = app.state
    state["program"]["days"] = []
    day = core.add_program_day(state)
    core.set_day_exercise_target(state, day["id"], "Squat", target_sets=3)
    core.set_day_exercise_target(state, day["id"], "Bench Press", target_sets=3)
    plan_screen.edit_mode = True
    plan_screen.render()

    assert [e["name"] for e in day["exercises"]] == ["Squat", "Bench Press"]

    squat_lbl = find_text(plan_screen, "Squat")
    assert squat_lbl is not None, "Squat satiri bulunamadi"
    squat_row = squat_lbl.parent
    down_btn = find_text(squat_row, "↓")
    assert down_btn is not None, "Squat satirinda asagi ok bulunamadi"
    click(down_btn)

    assert [e["name"] for e in day["exercises"]] == ["Bench Press", "Squat"], \
        "asagi ok Squat'i Bench Press'in ALTINA tasimali"

    plan_screen.render()
    # Squat artik 2. sirada (index 1) - kendi satirindaki YUKARI oku
    # tiklayinca tekrar 1. siraya (Bench Press'in USTUNE) donmeli.
    squat_lbl2 = find_text(plan_screen, "Squat")
    up_btn = find_text(squat_lbl2.parent, "↑")
    assert up_btn is not None
    click(up_btn)
    assert [e["name"] for e in day["exercises"]] == ["Squat", "Bench Press"], \
        "yukari ok Squat'i tekrar Bench Press'in USTUNE tasimali"

    # Gorunum modunda (Duzenle kapali) hareket satirlarinda ↑/↓/× hic
    # gorunmemeli - program YAPISINI degistiren butun butonlar gibi.
    plan_screen.edit_mode = False
    plan_screen.render()
    squat_lbl2 = find_text(plan_screen, "Squat")
    assert find_text(squat_lbl2.parent, "↓") is None, \
        "gorunum modunda hareket satirinda asagi ok gorunmemeli"

safe("reorder exercises within a day via ↑/↓ (edit mode only)",
     step_reorder_day_exercises_via_up_down)


def step_exercise_note_save_and_display():
    # UX (kullanicidan gelen istek - "bazı hareketlere not eklemek
    # istiyorum"): Hedef popup'indaki not kutusuna yazip Kaydet'e basinca
    # state'e islenmeli, gun kartinda kisa bir onizleme olarak gorunmeli.
    go("plan")
    state = app.state
    state["program"]["days"] = []
    day = core.add_program_day(state)
    core.set_day_exercise_target(state, day["id"], "Squat", target_sets=3)
    plan_screen.edit_mode = True
    plan_screen.render()

    squat_lbl = find_text(plan_screen, "Squat")
    assert squat_lbl is not None
    click(squat_lbl.parent)  # ClickableRow -> Hedef popup'ini acar
    Clock.tick()
    popup = top_popup("Hedef")
    assert popup is not None, "Hedef popup'i acilmadi"
    assert not [w for w in popup.walk() if isinstance(w, TextInput)], "not alani 'Diger ayarlar'da olmali"
    click(find_text(popup, "DİĞER AYARLAR"))

    note_boxes = [w for w in popup.walk() if isinstance(w, TextInput)]
    assert len(note_boxes) == 1, "Hedef popup'inda tam olarak bir not kutusu olmali"
    note_box = note_boxes[0]
    assert note_box.text == "", "yeni hareketin notu bos baslamali"
    note_box.text = "dizleri dışarı doğru it"

    save_btn = find_text(popup, "KAYDET")
    assert save_btn is not None, "Kaydet butonu bulunamadi"
    click(save_btn)

    assert day["exercises"][0]["note"] == "dizleri dışarı doğru it", \
        "not state'e kaydedilmedi"

    plan_screen.render()

    # Hedef popup'ini tekrar acinca ONCEDEN girilen not GERI YUKLENMELI
    # (targetSets/targetRepsMin gibi diger tum alanlarla AYNI davranis).
    squat_lbl2 = find_text(plan_screen, "Squat")
    click(squat_lbl2.parent)
    Clock.tick()
    popup2 = top_popup("Hedef")
    note_box2 = [w for w in popup2.walk() if isinstance(w, TextInput)][0]
    assert note_box2.text == "dizleri dışarı doğru it", \
        "Hedef popup'i tekrar acilinca onceki not geri yuklenmedi"
    popup2.dismiss(animation=False)

safe("exercise note: save in Hedef popup (Diğer ayarlar), persists, reopens expanded",
     step_exercise_note_save_and_display)


def step_exercise_note_shows_during_active_session():
    # UX: notun asil faydasi TAM DA antrenman SIRASINDA gorunmesi (ör.
    # "dirsekleri içeride tut") - bkz. exercise_card()'daki "NOT" satiri.
    go("program")
    state = app.state
    state["program"]["days"] = []
    day = core.add_program_day(state)
    core.set_day_exercise_target(state, day["id"], "Squat", target_sets=3,
                                  note="dizleri dışarı doğru it")
    core.start_session(state, day_id=day["id"])
    program_screen.render()
    try:
        assert find_text(program_screen, "dizleri dışarı doğru it", exact=False) is not None, \
            "not, aktif antrenman ekraninda gorunmuyor"
    finally:
        # Sonraki testleri etkilememesi icin aktif seansi temizle.
        core.discard_session(state)
        program_screen.render()

safe("exercise note: shows on the exercise card during an active session",
     step_exercise_note_shows_during_active_session)


def step_settings_export_import_desktop():
    go("settings")
    settings_screen.on_pre_enter()
    settings_screen.export_backup()  # platform != android -> writes to cwd
    import glob
    files = glob.glob("tonaj-yedek-*.json")
    assert files, "backup file not created"
    for f in files:
        os.remove(f)

safe("settings: export backup (desktop path)", step_settings_export_import_desktop)


def step_settings_reset_confirm_popup():
    go("settings")
    settings_screen.confirm_reset_all()
    popup = top_popup("Tüm Verileri Sıfırla")
    assert popup is not None
    vazgec = find_text(popup, "VAZGEÇ")
    assert vazgec is not None
    click(vazgec)

safe("settings: open reset confirm popup", step_settings_reset_confirm_popup)


def step_fit_popup_to_content_recovers_after_window_shrinks_and_restores():
    # KOK NEDEN DUZELTMESI (kullanicidan gelen GERCEK hata - Hareket Seç
    # popup'inda arama kutusu kullanip bir hareket sectikten sonra Hedef
    # popup'i, gunun diger kartlariyla KALICI olarak ust uste binmis/yanlis
    # boyutlu acildi, "bu sorun yeniden geri geldi" diye bildirildi):
    # shared.fit_popup_to_content(), cagrildigi ANDAKI Window.height'e gore
    # bir "cap" (ust sinir) hesaplayip popup'in yuksekligini SADECE
    # content.minimum_height degisince guncelliyordu. Android'de arama
    # kutusuna dokununca acilan klavye Window'u kucultuyor (adjustResize);
    # eger (gercek cihazlarda dogrulanan bir zamanlama sartinda) Hedef
    # popup'i klavye TAM kapanip Window TAM yuksekligine donmeden ONCE
    # olusturulursa, cap kucuk bir Window.height'e gore hesaplaniyor ve
    # icerik degismedigi surece BIR DAHA DUZELMIYORDU - Window sonradan
    # tam boyuna donse bile. Duzeltme: fit_popup_to_content artik Window'un
    # 'size' degisimini de dinliyor, boylece popup'in boyutu her zaman
    # Window'un GUNCEL boyutuna gore doğru kaliyor - popup ne zaman
    # olusturulmus olursa olsun.
    from kivy.uix.boxlayout import BoxLayout
    from kivy.uix.label import Label
    from kivy.metrics import dp
    from shared import fit_popup_to_content

    # NOT: shared.label() kendi texture_size'ina gore yuksekligini OTOMATIK
    # yeniden ayarliyor (bkz. o fonksiyondaki KOK NEDEN notu) - burada
    # ONGORULEBILIR/SABIT bir icerik yuksekligi lazim, o yuzden bilerek
    # duz bir Label (sabit height=dp(58)) kullaniyoruz.
    content = BoxLayout(orientation="vertical", size_hint_y=None)
    content.bind(minimum_height=content.setter("height"))
    for _ in range(8):
        content.add_widget(Label(text="satır", size_hint_y=None, height=dp(58)))

    popup = Popup(title="Test", content=content, size_hint=(0.9, None))
    popup.open(animation=False)
    for _ in range(3):
        Clock.tick()

    full_height = Window.height
    # Klavye acilmis gibi Window'u kucult (Android'in adjustResize'i).
    Window.size = (Window.width, int(Window.height * 0.55))
    for _ in range(3):
        Clock.tick()

    # Hedef popup'i (bizim testimizdeki bu popup), klavye TAM kapanmadan
    # (Window HALA kucukken) olusturulmus/boyutlandirilmis gibi simule et.
    fit_popup_to_content(popup, content)
    for _ in range(2):
        Clock.tick()
    shrunk_height = popup.height
    assert shrunk_height < content.height, (
        "test kurulumu gecersiz: popup, Window kucukken icerige sigacak "
        "kadar buyuk kalmis - kucultme testi anlamsizlasir")

    # Klavye kapanip Window tam yuksekligine donuyor.
    Window.size = (Window.width, full_height)
    for _ in range(3):
        Clock.tick()

    assert popup.height > shrunk_height, (
        f"Window tam yuksekligine donduktan SONRA popup.height hala "
        f"kucuk kaldi ({popup.height}) - fit_popup_to_content Window "
        f"resize'ina tepki vermiyor (bkz. bu testin ustundeki KOK NEDEN "
        f"notu, shared.fit_popup_to_content 'KOK NEDEN 2')")
    popup.dismiss(animation=False)

safe("fit_popup_to_content recovers after window shrinks (keyboard) and restores",
     step_fit_popup_to_content_recovers_after_window_shrinks_and_restores)


def step_stepper_double_press_does_not_leak_repeat_timer():
    # KOK NEDEN: kullanicidan gelen video, "+" tusuna basili tutmadan bile
    # agirlik degerinin sonsuza kadar artmaya devam ettigini gosterdi
    # (500 -> 515 -> 530 -> 557.5 kg, ~3 saniyede). Gercek cihazda bazen
    # bir dokunus on_press'i arada bir on_release olmadan iki kez
    # tetikleyebiliyor (dokunma/focus glitch'i). Eski make_hold() kodu
    # start()'i kosulsuz calistiriyordu; ikinci on_press, ilk cagridaki
    # Clock.schedule_interval referansini (ev[0]) uzerine yaziyor, o ilk
    # interval bir daha asla iptal edilemedigi icin sonsuza kadar calisip
    # degeri artirmaya devam ediyordu - tek bir on_release sadece IKINCI
    # (son kaydedilen) interval'i iptal ediyordu.
    #
    # Bu adim make_stepper()'i dogrudan (ekran akisindan bagimsiz) test
    # ederek bu senaryoyu yeniden uretir: iki on_press, sonra sadece BIR
    # on_release, sonra daha fazla Clock.tick() - deger duzeltmeden ONCE
    # artmaya devam ederdi, duzeltmeden SONRA durmasi gerekir.
    from shared import make_stepper

    stepper = make_stepper("Test", 10, step=2.5, decimals=True)
    row = stepper.children[0]
    plus = row.children[0]
    assert plus.text == "+", f"beklenen '+' butonu, bulunan: {plus.text!r}"

    plus.dispatch("on_press")
    plus.dispatch("on_press")
    for _ in range(15):
        Clock.tick()
    plus.dispatch("on_release")
    value_after_release = stepper.value

    for _ in range(15):
        Clock.tick()
    assert stepper.value == value_after_release, (
        f"on_release sonrasi deger hala artmaya devam ediyor "
        f"({value_after_release} -> {stepper.value}) - ikinci on_press, "
        f"ilk Clock.schedule_interval'i sizdirdi (leak). Bkz. "
        f"shared.make_stepper() icindeki make_hold() 'KOK NEDEN' notu.")

safe("stepper: art arda gelen on_press (on_release'siz) tekrar zamanlayicisini sizdirmiyor",
     step_stepper_double_press_does_not_leak_repeat_timer)


def step_library_rename_exercise_keeps_history():
    from kivy.uix.textinput import TextInput as _TI
    app.state["history"] = [
        {"id": "r1", "startedAt": 1000, "dayId": None, "dayName": "X", "isDeload": False, "note": "",
         "exercises": [{"name": "Yanlis Isim", "sets": [{"weight": 40, "reps": 10, "isWarmup": False}]}]},
    ]
    go("library")
    library_screen = sm.get_screen("library")
    library_screen.on_pre_enter()
    lbl = find_text(library_screen, "Yanlis Isim")
    assert lbl is not None, "Hareketler ekraninda hareket satiri yok"
    row = lbl
    while row is not None and type(row).__name__ != "_TapCard":
        row = row.parent
    assert row is not None, "satir dokunulabilir (_TapCard) degil"
    row.dispatch("on_release")
    popup = top_popup("Hareketi Düzenle")
    assert popup is not None, "yeniden adlandirma popup'i acilmadi"
    ti = [w for w in popup.walk() if isinstance(w, _TI)][0]
    assert ti.text == "Yanlis Isim"
    ti.text = "Dogru Isim"
    click(find_text(popup, "KAYDET", exact=False) or find_text(popup, "Kaydet"))
    assert app.state["history"][0]["exercises"][0]["name"] == "Dogru Isim"
    assert app.state["history"][0]["exercises"][0]["sets"][0]["weight"] == 40
    assert find_text(library_screen, "Dogru Isim") is not None, "liste yenilenmedi"

safe("library: rename exercise keeps history", step_library_rename_exercise_keeps_history)


def step_stepper_slide_off_release_stops_repeat():
    # Kivy ButtonBehavior, parmak dugmenin DISINDA kaldirilirsa on_release
    # tetiklemez, sadece state'i "normal"e dondurur (_do_release). Eskiden
    # bu durumda tekrar zamanlayicisi sonsuza kadar calisiyordu.
    from shared import make_stepper
    stepper = make_stepper("Test", 10, step=2.5, decimals=True, max_val=500)
    plus = stepper.children[0].children[0]
    plus.dispatch("on_press")
    plus.state = "down"
    for _ in range(3):
        Clock.tick(); time.sleep(0.13)
    plus.state = "normal"  # parmak disarida kaldirildi: on_release YOK
    Clock.tick(); time.sleep(0.13); Clock.tick()
    settled = stepper.value
    for _ in range(10):
        Clock.tick(); time.sleep(0.13)
    assert stepper.value == settled, (
        f"parmak dugme disinda kaldirilinca deger artmaya devam etti ({settled} -> {stepper.value})")

safe("stepper: parmak dugme disinda birakilinca tekrar durur", step_stepper_slide_off_release_stops_repeat)


def _card_steppers(screen):
    """Aktif antrenman ekranindaki +/- sayaclari (agirlik, tekrar sirasiyla)."""
    from kivy.uix.boxlayout import BoxLayout as _BL
    return [w for w in screen.walk() if isinstance(w, _BL) and hasattr(w, "value")]


def _fresh_free_session_with(exercise):
    app.state["activeSession"] = None
    program_screen.edit_mode = False
    core.start_session(app.state)
    core.add_exercise_to_session(app.state, exercise)
    go("program")
    program_screen.render()


def step_zero_kg_set_can_be_logged_and_form_remembers_last_values():
    _fresh_free_session_with("Chin-up")
    w, r = _card_steppers(program_screen)[:2]
    w.value, r.value = 0.0, 8
    click(find_text(program_screen, "+ SETİ EKLE"))
    sets = app.state["activeSession"]["exercises"][0]["sets"]
    assert len(sets) == 1 and sets[0]["weight"] == 0.0 and sets[0]["reps"] == 8, "0 kg set kaydedilmedi"

    # Ikinci set: form son girilen degerlerle (0 kg x 8) acilmali
    w, r = _card_steppers(program_screen)[:2]
    assert (w.value, r.value) == (0.0, 8), f"form son degerleri hatirlamadi: {w.value}, {r.value}"
    w.value, r.value = 85.0, 7
    click(find_text(program_screen, "+ SETİ EKLE"))
    w, r = _card_steppers(program_screen)[:2]
    assert (w.value, r.value) == (85.0, 7), "form son girilen degerleri tutmali"
    app.state["activeSession"] = None

safe("active session: 0 kg set works and form remembers last values",
     step_zero_kg_set_can_be_logged_and_form_remembers_last_values)


def step_set_numbering_skips_warmups():
    _fresh_free_session_with("Squat")
    from kivy.uix.togglebutton import ToggleButton as _TB
    w, r = _card_steppers(program_screen)[:2]
    tb = [x for x in program_screen.walk() if isinstance(x, _TB)][0]
    w.value, r.value = 40.0, 10
    tb.state = "down"
    click(find_text(program_screen, "+ SETİ EKLE"))      # isinma
    w, r = _card_steppers(program_screen)[:2]
    tb = [x for x in program_screen.walk() if isinstance(x, _TB)][0]
    tb.state = "normal"
    w.value, r.value = 80.0, 5
    click(find_text(program_screen, "+ SETİ EKLE"))      # 1. calisma seti
    assert find_text(program_screen, "ISI") is not None
    assert find_text(program_screen, "1") is not None, "ilk calisma seti '1' olmali"
    assert find_text(program_screen, "2") is None, "isinma seti numaralandirmaya katilmamali"
    app.state["activeSession"] = None

safe("active session: working-set numbering ignores warm-ups", step_set_numbering_skips_warmups)


def step_hedef_popup_fits_phone_window_and_scrolls():
    from kivy.uix.scrollview import ScrollView as _SV
    full = Window.size
    try:
        app.state["activeSession"] = None
        app.state["program"]["days"] = []
        day = core.add_program_day(app.state)
        core.set_day_exercise_target(app.state, day["id"], "Squat", target_sets=3)
        plan_screen.edit_mode = True
        go("plan")
        plan_screen.render()
        Window.size = (360, 640)
        for _ in range(3):
            Clock.tick()
        click(find_text(plan_screen, "Squat").parent)
        Clock.tick()
        popup = top_popup("Hedef")
        assert popup is not None
        click(find_text(popup, "DİĞER AYARLAR"))
        for _ in range(3):
            Clock.tick()
        assert popup.height <= Window.height * 0.9 + 1, f"popup ekrana sigmiyor: {popup.height}"
        sv = [w for w in popup.walk() if isinstance(w, _SV)][0]
        assert sv.height < sv.children[0].height, "govde kaydirilabilir olmali (icerik sigmiyor)"
        save = find_text(popup, "KAYDET", exact=False)
        assert save is not None
        # Kaydet butonu popup govdesinin sinirlari icinde kalmali (kirpilmamali)
        assert save.top <= popup.top and save.y >= popup.y, "Kaydet butonu popup disina tasti"

        # tekrar min > max reddedilir
        steppers = [w for w in popup.walk() if hasattr(w, "value") and w.__class__.__name__ == "BoxLayout"]
        rmin, rmax = steppers[1], steppers[2]
        rmin.value, rmax.value = 12, 8
        click(save)
        assert top_popup("Hedef") is popup, "gecersiz tekrar araligi kabul edildi"
        popup.dismiss(animation=False)
    finally:
        Window.size = full
        for _ in range(3):
            Clock.tick()
        plan_screen.edit_mode = False

safe("Hedef popup: fits a phone-height window, body scrolls, rejects min>max",
     step_hedef_popup_fits_phone_window_and_scrolls)


def step_deload_asks_for_confirmation():
    app.state["activeSession"] = None
    app.state["program"]["days"] = []
    day = core.add_program_day(app.state)
    core.set_day_exercise_target(app.state, day["id"], "Squat", target_sets=3)
    plan_screen.edit_mode = False
    go("plan")
    plan_screen.render()
    from kivy.uix.button import Button
    click([b for b in find_all_text(plan_screen, "Deload") if isinstance(b, Button)][0])
    popup = top_popup("Deload Antrenmanı")
    assert popup is not None and app.state["activeSession"] is None, "deload onaysiz basladi"
    popup.dismiss(animation=False)

safe("deload start asks for confirmation", step_deload_asks_for_confirmation)


def step_lb_mode_shows_rounded_weights():
    app.state["activeSession"] = None
    app.state["settings"]["weightUnit"] = "lb"
    try:
        app.state["program"]["days"] = []
        day = core.add_program_day(app.state)
        core.set_day_exercise_target(app.state, day["id"], "Squat", target_sets=3, target_weight=100)
        core.start_session(app.state, day["id"])
        go("program")
        program_screen.render()
        w = _card_steppers(program_screen)[0]
        assert w.value == 220.5, f"lb modunda 100kg ~220.462 yerine 220.5 gosterilmeli, bulunan {w.value}"
    finally:
        app.state["settings"]["weightUnit"] = "kg"
        app.state["activeSession"] = None

safe("lb mode: weights shown rounded to 0.5 lb", step_lb_mode_shows_rounded_weights)


def step_import_and_reset_keep_safety_copies():
    import json as _json
    import glob
    from screens.settings import SettingsScreen
    st_screen = sm.get_screen("settings")
    base = app.state_path()
    app.state["library"] = ["Mevcut Veri"]

    # bozuk dosya: mevcut veriye DOKUNMAZ
    st_screen.apply_import(b"{bozuk")
    assert app.state["library"] == ["Mevcut Veri"]
    # Tonaj yedegi olmayan JSON: reddedilir
    st_screen.apply_import(b'{"foo": 1}')
    assert app.state["library"] == ["Mevcut Veri"]
    # eksik alanli (eski) ama gecerli yedek: kabul edilir, onarilir, guvenlik kopyasi alinir
    old = {"history": [], "program": {"days": []}, "library": ["Yedekten"], "activeSession": None}
    st_screen.apply_import(_json.dumps(old).encode("utf-8"))
    assert app.state["library"] == ["Yedekten"] and app.state["muscleGroups"]
    copies = glob.glob(base + ".pre-import-*.json")
    assert copies, "yedekten yuklemeden once guvenlik kopyasi alinmadi"
    with open(copies[-1], encoding="utf-8") as f:
        assert _json.load(f)["library"] == ["Mevcut Veri"]

    # sifirlama: guvenlik kopyasi alinir
    st_screen.confirm_reset_all()
    popup = top_popup("Tüm Verileri Sıfırla")
    assert popup is not None
    click(find_text(popup, "EVET, SIFIRLA", exact=False))
    assert app.state["library"] == []
    assert glob.glob(base + ".pre-reset-*.json"), "sifirlamadan once guvenlik kopyasi alinmadi"
    assert isinstance(SettingsScreen, type)

safe("settings: import validates + reset/import keep safety copies", step_import_and_reset_keep_safety_copies)


def _x_buttons(screen):
    from kivy.uix.button import Button as _B
    return [b for b in screen.walk() if isinstance(b, _B) and b.text == "×"]


def step_rest_timer_starts_after_working_set_and_can_be_controlled():
    from kivy.uix.togglebutton import ToggleButton as _TB
    program_screen.stop_rest(refresh=False)
    app.state["settings"]["restSeconds"] = 90
    _fresh_free_session_with("Squat")
    assert program_screen.rest_mode() == "idle"
    assert find_text(program_screen, "DİNLENME  1:30", exact=False) is not None, "bosta varsayilan sure gorunmeli"

    # isinma seti sayaci BASLATMAZ
    w, r = _card_steppers(program_screen)[:2]
    tb = [x for x in program_screen.walk() if isinstance(x, _TB)][0]
    w.value, r.value = 40.0, 10
    tb.state = "down"
    click(find_text(program_screen, "+ SETİ EKLE"))
    assert program_screen.rest_mode() == "idle", "isinma seti dinlenme sayacini baslatmamali"

    # calisma seti baslatir
    w, r = _card_steppers(program_screen)[:2]
    tb = [x for x in program_screen.walk() if isinstance(x, _TB)][0]
    tb.state = "normal"
    w.value, r.value = 80.0, 5
    click(find_text(program_screen, "+ SETİ EKLE"))
    assert program_screen.rest_mode() == "running", "calisma seti sonrasi sayac baslamali"
    left = program_screen._rest["end"] - time.time()
    assert 88 <= left <= 91, f"kalan sure ~90 olmali: {left}"
    assert find_text(program_screen, "ATLA") is not None

    # calisirken +15 kalan sureyi uzatir, ayari degistirmez
    before = program_screen._rest["end"]
    program_screen.rest_adjust(15)
    assert abs((program_screen._rest["end"] - before) - 15) < 0.01
    assert app.state["settings"]["restSeconds"] == 90

    # sure dolunca "done"
    program_screen._rest["end"] = time.time() - 1
    program_screen._rest_tick()
    assert program_screen.rest_mode() == "done"
    assert find_text(program_screen, "SÜRE DOLDU", exact=False) is not None
    click(find_text(program_screen, "KAPAT"))
    assert program_screen.rest_mode() == "idle"

    # beklerken +/-15 varsayilani degistirir ve kaydeder, 15-600 araliginda kalir
    program_screen.rest_adjust(15)
    assert app.state["settings"]["restSeconds"] == 105
    for _ in range(100):
        program_screen.rest_adjust(-15)
    assert app.state["settings"]["restSeconds"] == 15
    app.state["settings"]["restSeconds"] = 90

    # elle baslat / ATLA
    click(find_text(program_screen, "BAŞLAT"))
    assert program_screen.rest_mode() == "running"
    click(find_text(program_screen, "ATLA"))
    assert program_screen.rest_mode() == "idle"
    assert program_screen._rest["ev"] is None, "zamanlayici sizdi"

    # antrenman bitince sayac durur
    program_screen.start_rest()
    program_screen.finish_session_ui()
    assert program_screen.rest_mode() == "idle" and program_screen._rest["ev"] is None
    app.state["activeSession"] = None

safe("rest timer: starts after working set, adjustable, skippable, stops on finish",
     step_rest_timer_starts_after_working_set_and_can_be_controlled)


def step_removed_set_can_be_undone():
    _fresh_free_session_with("Squat")
    for wt, rp in ((60.0, 8), (80.0, 5), (100.0, 3)):
        w, r = _card_steppers(program_screen)[:2]
        w.value, r.value = wt, rp
        click(find_text(program_screen, "+ SETİ EKLE"))
    sets = lambda: [x["weight"] for x in app.state["activeSession"]["exercises"][0]["sets"]]
    assert sets() == [60.0, 80.0, 100.0]
    assert program_screen._undo_row.height == 0, "geri al satiri basta gizli olmali"

    # ortadaki seti sil (ilk '×' hareketin kendisi, sonrakiler setler)
    program_screen.stop_rest()
    _x_buttons(program_screen)[::-1][1].dispatch("on_release")   # ekranda 2. set (80)
    assert sets() == [60.0, 100.0], sets()
    assert program_screen._undo_row.height > 0, "silince geri al satiri gorunmeli"
    click(find_text(program_screen, "GERİ AL"))
    assert sets() == [60.0, 80.0, 100.0], f"geri alma seti yerine koymadi: {sets()}"
    assert program_screen._undo_row.height == 0

    # hareket cikarilinca bekleyen geri alma gecersiz olur
    _x_buttons(program_screen)[::-1][0].dispatch("on_release")
    assert program_screen._undo is not None
    program_screen._undo["ex_index"] = 5
    program_screen.undo_remove_set()
    assert sets() == [60.0, 80.0], "gecersiz geri alma seti geri koymamali"
    app.state["activeSession"] = None

safe("active session: removed set can be undone", step_removed_set_can_be_undone)


def step_set_can_be_edited_by_tapping():
    _fresh_free_session_with("Squat")
    w, r = _card_steppers(program_screen)[:2]
    w.value, r.value = 80.0, 5
    click(find_text(program_screen, "+ SETİ EKLE"))
    lbl = find_text(program_screen, "80kg × 5")
    assert lbl is not None
    row = lbl
    while row is not None and type(row).__name__ != "ClickableRow":
        row = row.parent
    assert row is not None, "set satiri dokunulabilir degil"
    row.dispatch("on_release")
    popup = top_popup("Seti Düzenle")
    assert popup is not None, "set duzenleme penceresi acilmadi"
    from kivy.uix.boxlayout import BoxLayout as _BL
    ew, er = [x for x in popup.walk() if isinstance(x, _BL) and hasattr(x, "value")][:2]
    assert (ew.value, er.value) == (80.0, 5)
    ew.value, er.value = 82.5, 4
    click(find_text(popup, "KAYDET", exact=False) or find_text(popup, "Kaydet"))
    st = app.state["activeSession"]["exercises"][0]["sets"][0]
    assert (st["weight"], st["reps"]) == (82.5, 4), st
    assert find_text(program_screen, "82.5kg × 4") is not None, "kart yenilenmedi"
    assert top_popup("Seti Düzenle") is None, "kaydedince pencere kapanmali"

    # degistirmeden kaydetmek kesin kg degerini bozmaz (lb yuvarlamasi)
    app.state["activeSession"]["exercises"][0]["sets"][0]["weight"] = 100.0
    app.state["settings"]["weightUnit"] = "lb"
    try:
        program_screen.render()
        lbl = find_text(program_screen, "220.462lb × 4") or find_text(program_screen, "lb × 4", exact=False)
        row = lbl
        while row is not None and type(row).__name__ != "ClickableRow":
            row = row.parent
        row.dispatch("on_release")
        popup = top_popup("Seti Düzenle")
        click(find_text(popup, "KAYDET", exact=False) or find_text(popup, "Kaydet"))
        assert app.state["activeSession"]["exercises"][0]["sets"][0]["weight"] == 100.0
    finally:
        app.state["settings"]["weightUnit"] = "kg"
        app.state["activeSession"] = None

safe("active session: tapping a set edits it (and keeps exact kg when unchanged)",
     step_set_can_be_edited_by_tapping)


def step_progress_badge_shows_done_over_target():
    app.state["program"]["days"] = []
    day = core.add_program_day(app.state)
    core.set_day_exercise_target(app.state, day["id"], "Squat", target_sets=2, target_weight=100)
    core.start_session(app.state, day["id"])
    go("program")
    program_screen.render()
    assert find_text(program_screen, "0/2 SET", exact=False) is not None
    for _ in range(2):
        w, r = _card_steppers(program_screen)[:2]
        w.value, r.value = 100.0, 5
        click(find_text(program_screen, "+ SETİ EKLE"))
        if _ == 0:
            assert find_text(program_screen, "1/2 SET", exact=False) is not None
            assert find_text(program_screen, "SET · TAMAM", exact=False) is None
    assert (find_text(program_screen, "2/2 SET · TAMAM", exact=False) is not None
            or find_text(program_screen, "2/2") is not None)
    program_screen.stop_rest(refresh=False)
    app.state["activeSession"] = None

safe("active session: progress badge shows done/target", step_progress_badge_shows_done_over_target)


def _chooser(popup):
    from shared import IncrementChooser
    found = [w for w in popup.walk() if isinstance(w, IncrementChooser)]
    assert found, "artis adimi secici bulunamadi"
    return found[0]


def _chooser_press(chooser, sign, times):
    for _ in range(times):
        click(find_all_text(chooser, sign)[0])


def _hist_session(name, sets, started_at, sid, day_id=None):
    # Kucuk test zaman damgalari (1000, 2000) siralamayi korur ama yakin tarihe
    # cevrilir; yoksa 1970 tarihli kayitlar "ara verme" (14+ gun) kuralini tetikler.
    if started_at < 10 ** 11:
        started_at = core.now_ms() - 3 * 86400000 + int(started_at) * 1000
    return {"id": sid, "startedAt": started_at, "dayId": day_id, "dayName": None, "isDeload": False,
            "note": "", "exercises": [{"name": name, "sets": [{"weight": w, "reps": r} for w, r in sets]}]}


def step_suggestion_line_explains_why():
    app.state["activeSession"] = None
    app.state["program"]["days"] = []
    app.state["history"] = []
    day = core.add_program_day(app.state)
    core.set_day_exercise_target(app.state, day["id"], "Leg Press", target_sets=3,
                                 target_reps_min=8, target_reps_max=12)
    app.state["history"] = [_hist_session("Leg Press", [(100, 12)] * 3, 1000, "h1", day["id"])]
    core.start_session(app.state, day["id"])
    go("program"); program_screen.render()
    assert find_text(program_screen, "AYNI · 1/2") is not None, "kisa etiket yok"
    assert "tavandasın (1/2 antrenman)" in _explain(), "bekleme gerekcesi yok"
    assert find_text(program_screen, "RIR", exact=False) is None, "RIR arayuzde gorunmemeli"
    app.state["activeSession"] = None

    app.state["history"].insert(0, _hist_session("Leg Press", [(100, 12)] * 3, 2000, "h2", day["id"]))
    core.start_session(app.state, day["id"])
    program_screen.render()
    assert "artış zamanı" in _explain(), "artis gerekcesi yok"
    assert find_text(program_screen, "102.5", exact=False) is not None
    assert find_text(program_screen, "ARTIR", exact=False) is not None
    app.state["activeSession"] = None

    app.state["history"][0] = _hist_session("Leg Press", [(100, 12)] * 2, 2000, "h2", day["id"])
    core.start_session(app.state, day["id"])
    program_screen.render()
    assert "2/3 set yapılmış" in _explain(), "eksik set gerekcesi yok"
    app.state["activeSession"] = None
    app.state["history"] = []

safe("suggestion line explains why (wait / ready / incomplete), no RIR shown",
     step_suggestion_line_explains_why)


def step_increment_step_chooser_in_hedef_popup_changes_form_step_and_suggestion():
    app.state["activeSession"] = None
    app.state["program"]["days"] = []
    app.state["incrementSteps"] = {}
    day = core.add_program_day(app.state)
    core.set_day_exercise_target(app.state, day["id"], "Leg Press", target_sets=2,
                                 target_reps_min=8, target_reps_max=12)
    go("program"); program_screen.render()
    program_screen.open_target_editor(day, "Leg Press")
    popup = top_popup("Hedef")
    assert popup is not None
    click(find_text(popup, "DİĞER AYARLAR"))
    assert find_text(popup, "Artış adımı (makineye göre)", exact=False) is not None
    chooser = _chooser(popup)
    assert chooser.value is None, "dokunulmadan varsayilan (None) kalmali"
    _chooser_press(chooser, "+", 10)          # 2.5 -> 5.0 (0.25'lik adimlarla)
    assert chooser.value == 5.0, chooser.value
    click(find_text(popup, "KAYDET", exact=False) or find_text(popup, "Kaydet"))
    assert app.state["incrementSteps"].get("Leg Press") == 5.0, app.state["incrementSteps"]

    # set formundaki agirlik sayaci artik 5'er artar
    app.state["history"] = [_hist_session("Leg Press", [(60, 12)] * 2, 1000, "a", day["id"]),
                            _hist_session("Leg Press", [(60, 12)] * 2, 2000, "b", day["id"])]
    core.start_session(app.state, day["id"])
    program_screen.render()
    w = _card_steppers(program_screen)[0]
    assert w.value == 65.0, f"oneri 60+5=65 olmali: {w.value}"
    plus = [b for b in find_all_text(program_screen, "+")][0]
    click(plus)
    # Set formundaki sayac HER hareketde sabit 0.5 kg; hareketin artis adimi sadece oneri icin
    assert w.value == 65.5, f"form sayaci sabit 0.5 artmali: {w.value}"

    # varsayilana donus
    app.state["activeSession"] = None
    program_screen.open_target_editor(day, "Leg Press")
    popup = top_popup("Hedef")
    chooser = _chooser(popup)
    assert chooser.value == 5.0, "kayitli adim acilista gorunmeli"
    click(find_text(popup, "VARSAYILAN", exact=False))
    assert chooser.value is None
    click(find_text(popup, "KAYDET", exact=False) or find_text(popup, "Kaydet"))
    assert "Leg Press" not in app.state["incrementSteps"]
    app.state["history"] = []

safe("Hedef popup: increment step chooser sets per-exercise step (form + suggestion)",
     step_increment_step_chooser_in_hedef_popup_changes_form_step_and_suggestion)


def step_library_popup_saves_step_and_rename_carries_it():
    app.state["incrementSteps"] = {}
    app.state["history"] = [_hist_session("Machine Row", [(40, 10)], 1000, "m1")]
    go("library"); library_screen.render()
    library_screen.open_rename("Machine Row")
    popup = top_popup("Hareketi Düzenle")
    assert popup is not None
    chooser = _chooser(popup)
    _chooser_press(chooser, "+", 5)           # 2.5 -> 3.75 (serbest deger)
    assert chooser.value == 3.75, chooser.value
    click(find_text(popup, "KAYDET", exact=False) or find_text(popup, "Kaydet"))
    assert app.state["incrementSteps"].get("Machine Row") == 3.75

    library_screen.open_rename("Machine Row")
    popup = top_popup("Hareketi Düzenle")
    from kivy.uix.textinput import TextInput as _TI2
    ti = [w for w in popup.walk() if isinstance(w, _TI2)][0]
    ti.text = "Seated Machine Row"
    chooser = _chooser(popup)
    assert chooser.value == 3.75, "kayitli ozel adim popup'ta gorunmeli"
    _chooser_press(chooser, "+", 15)          # 3.75 -> 7.5
    click(find_text(popup, "KAYDET", exact=False) or find_text(popup, "Kaydet"))
    assert app.state["history"][0]["exercises"][0]["name"] == "Seated Machine Row"
    assert app.state["incrementSteps"].get("Seated Machine Row") == 7.5
    assert "Machine Row" not in app.state["incrementSteps"]
    app.state["history"] = []
    app.state["incrementSteps"] = {}

safe("library: edit popup saves increment step (with and without rename)",
     step_library_popup_saves_step_and_rename_carries_it)


def _open_rules_editor():
    app.state["activeSession"] = None
    plan_screen.edit_mode = False
    go("plan"); plan_screen.render()
    click(find_text(plan_screen, "Kuralları düzenle"))
    pop = top_popup("Program kuralları")
    assert pop is not None, "Kurallari duzenle penceresi acilmadi"
    return pop


def step_rules_editor_progression_sessions_toggle():
    core.set_program_rules(app.state, progressionSessions=2)
    pop = _open_rules_editor()
    click(find_text(pop, "1 antrenman"))
    click(find_text(pop, "Kaydet"))
    assert top_popup("Program kuralları") is None
    assert core.program_rules(app.state)["progressionSessions"] == 1
    assert find_text(plan_screen, "tavan tekrara 1 antrenmanda", exact=False) is not None, \
        "profil kartindaki kural metni guncellenmeli"
    pop = _open_rules_editor()
    click(find_text(pop, "2 antrenman"))
    click(find_text(pop, "Kaydet"))
    assert core.program_rules(app.state)["progressionSessions"] == 2
    # Ayarlar ekraninda artik ilerleme ayari yok
    go("settings"); settings_screen.render()
    assert find_text(settings_screen, "1 ANTRENMAN") is None

safe("program rules: progression sessions toggle (1 / 2)", step_rules_editor_progression_sessions_toggle)


def step_rules_editor_default_increment_step_saves_and_applies():
    app.state["settings"]["weightUnit"] = "kg"
    core.set_program_rules(app.state, defaultIncrementKg=2.5)
    app.state["incrementSteps"] = {}
    go("settings"); settings_screen.render()
    assert find_text(settings_screen, "Varsayılan artış adımı", exact=False) is None, "adim artik Program'da"
    pop = _open_rules_editor()
    step = plan_screen._rules_step
    assert find_text(pop, "Varsayılan artış adımı (kg)") is not None
    for _ in range(10):
        click(find_all_text(step, "+")[0])  # 2.5 -> 5.0 (0.25'lik adim)
    click(find_text(pop, "Kaydet"))
    assert core.program_rules(app.state)["defaultIncrementKg"] == 5.0
    assert core.increment_for("Barbell Curl", app.state) == 5.0
    assert core.increment_for("Ab Wheel Rollout", app.state) == 0
    # dokunmadan kaydetmek degeri bozmaz
    pop = _open_rules_editor()
    click(find_text(pop, "Kaydet"))
    assert core.program_rules(app.state)["defaultIncrementKg"] == 5.0
    core.set_program_rules(app.state, defaultIncrementKg=2.5)

safe("program rules: default increment step saved and applied",
     step_rules_editor_default_increment_step_saves_and_applies)


def _exercise_card_widget(screen, name):
    from shared import Card
    w = find_text(screen, name)
    while w is not None and not isinstance(w, Card):
        w = w.parent
    assert w is not None, f"{name} karti bulunamadi"
    return w


def step_exercise_card_shows_progress_state():
    app.state["activeSession"] = None
    app.state["program"]["days"] = []
    app.state["history"] = []
    day = core.add_program_day(app.state)
    core.set_day_exercise_target(app.state, day["id"], "Squat", target_sets=2,
                                 target_reps_min=8, target_reps_max=12)
    core.start_session(app.state, day["id"])
    go("program"); program_screen.render()
    card = _exercise_card_widget(program_screen, "Squat")
    assert card.opacity == 1
    assert not card.canvas.after.children, "siradaki (set girilmemis) kartta ek cizim olmamali"

    def add(wt, rp):
        w, r = _card_steppers(program_screen)[:2]
        w.value, r.value = wt, rp
        click(find_text(program_screen, "+ SETİ EKLE"))

    add(60.0, 8)                       # 1/2: uzerinde calisiliyor -> belirgin kenarlik
    card = _exercise_card_widget(program_screen, "Squat")
    assert card.opacity == 1
    n_active = len(card.canvas.after.children)
    assert n_active > 0, "calisilan kartta kenarlik cizilmeli"
    add(60.0, 8)                       # 2/2: tamam -> soluk + sol vurgu cizgisi
    card = _exercise_card_widget(program_screen, "Squat")
    assert abs(card.opacity - 0.78) < 0.001, card.opacity
    assert len(card.canvas.after.children) > 0
    # tekrar tekrar rebuild cizimi/baglantiyi sisirmez
    counts = set()
    for _ in range(5):
        program_screen.stop_rest()
        _x_buttons(program_screen)[::-1][0].dispatch("on_release")       # son seti sil (geri al listesi)
        click(find_text(program_screen, "GERİ AL"))
        card = _exercise_card_widget(program_screen, "Squat")
        counts.add(len(card.canvas.after.children))
    assert len(counts) == 1, f"her rebuild'de cizim birikiyor: {counts}"
    # set silinince tamamdan calisilana doner
    _x_buttons(program_screen)[::-1][0].dispatch("on_release")
    card = _exercise_card_widget(program_screen, "Squat")
    assert card.opacity == 1, "tamam durumu set silinince kalkmali"
    program_screen.stop_rest(refresh=False)
    app.state["activeSession"] = None

safe("active session: exercise card shows pending / active / done state",
     step_exercise_card_shows_progress_state)


def step_theme_keeps_accent_for_actions_only():
    import shared as sh
    # secili durum sakin gri, vurgu rengi degil
    app.state["settings"]["weightUnit"] = "kg"
    go("settings"); settings_screen.render()
    kg = find_text(settings_screen, "KG")
    lb = find_text(settings_screen, "LB")
    kg_btn = kg if hasattr(kg, "background_color") else kg.parent
    lb_btn = lb if hasattr(lb, "background_color") else lb.parent
    assert tuple(kg_btn.background_color) == tuple(sh.SELECTED), kg_btn.background_color
    assert tuple(lb_btn.background_color) == tuple(sh.RAISED)
    assert tuple(kg_btn.background_color) != tuple(sh.ACCENT)
    # alt gezinme: aktif sekme vurgu renginde degil
    root = app.root_widget
    for name, (pill, lbl, icon) in root._nav_tabs.items():
        if root.sm.current == name:
            assert tuple(lbl.color) == tuple(sh.TEXT), "aktif sekme sakin renkte olmali"
            assert tuple(pill.rgba) != tuple(sh.ACCENT), "aktif hap zemini yumusak olmali"
            assert tuple(icon.color) == tuple(sh.ACCENT), "aktif sekmenin ikonu vurgulu"
        else:
            assert tuple(icon.color) != tuple(sh.ACCENT)

safe("theme: selected states are calm (not accent)", step_theme_keeps_accent_for_actions_only)


def step_suggestion_line_highlights_only_when_it_is_time_to_increase():
    import shared as sh
    app.state["activeSession"] = None
    app.state["program"]["days"] = []
    day = core.add_program_day(app.state)
    core.set_day_exercise_target(app.state, day["id"], "Leg Press", target_sets=3,
                                 target_reps_min=8, target_reps_max=12)
    app.state["history"] = [_hist_session("Leg Press", [(100, 12)] * 3, 1000, "h1", day["id"])]
    core.start_session(app.state, day["id"])
    go("program"); program_screen.render()
    etiket = find_text(program_screen, "ÖNERİ")
    assert tuple(etiket.color) == tuple(sh.STEEL), "bekleme durumunda etiket mavi kalmali"
    app.state["activeSession"] = None
    app.state["history"].insert(0, _hist_session("Leg Press", [(100, 12)] * 3, 2000, "h2", day["id"]))
    core.start_session(app.state, day["id"])
    program_screen.render()
    etiket = find_text(program_screen, "ÖNERİ")
    assert tuple(etiket.color) == tuple(sh.ACCENT), "artis zamaninda etiket vurgu renginde olmali"
    tag = find_text(program_screen, "ARTIR", exact=False)
    assert tuple(tag.color) == tuple(sh.ACCENT)
    app.state["activeSession"] = None
    app.state["history"] = []

safe("suggestion line: accent only when it is time to increase",
     step_suggestion_line_highlights_only_when_it_is_time_to_increase)


def step_ad_hoc_exercise_shows_increase_suggestion():
    app.state["activeSession"] = None
    app.state["program"]["days"] = []
    app.state["history"] = [_hist_session("Leg Press", [(100, 12)] * 3, 1000, "a1"),
                            _hist_session("Leg Press", [(100, 12)] * 3, 2000, "a2")]
    core.start_session(app.state)                 # serbest antrenman
    core.add_exercise_to_session(app.state, "Leg Press")
    go("program"); program_screen.render()
    txt = _explain()
    assert "artış zamanı" in txt, "ad-hoc harekette artis onerisi yok"
    assert find_text(program_screen, "102.5", exact=False) is not None
    assert "aralığı 8-12 kullanıldı" in txt, "varsayilan aralik belirtilmeli"
    w = _card_steppers(program_screen)[0]
    assert w.value == 102.5, f"form oneriyle acilmali: {w.value}"
    app.state["activeSession"] = None
    app.state["history"] = []

safe("ad-hoc exercise (not in program) shows increase suggestion", step_ad_hoc_exercise_shows_increase_suggestion)


def step_weight_stepper_is_always_half_kg_and_accepts_manual_entry():
    app.state["activeSession"] = None
    app.state["program"]["days"] = []
    app.state["history"] = []
    app.state["settings"]["weightUnit"] = "kg"
    app.state["incrementSteps"] = {"Squat": 5.0, "Leg Curl": 1.25}      # oneri adimlari FARKLI olsa da
    core.start_session(app.state)
    for n in ("Squat", "Leg Curl"):
        core.add_exercise_to_session(app.state, n)
    go("program"); program_screen.render()
    ws = []
    for n in ("Leg Curl", "Squat"):           # tek hareket odakli: sirayla ac
        program_screen.open_exercise(n)
        found = [w for w in program_screen.walk() if hasattr(w, "value_tap")]
        assert len(found) == 1, "sadece acik hareketin formu gorunmeli; agirlik dokunulabilir olmali"
        ws.append(found[0])
    for w in ws:
        w.value = 40.0
        plus = find_all_text(w, "+")[0]
        click(plus)
        assert w.value == 40.5, f"HER harekette +0.5 olmali: {w.value}"
        minus = find_all_text(w, "−")[0]
        click(minus); click(minus)
        assert w.value == 39.5

    # dokununca sayi tus takimi acilir (sistem klavyesi degil), deger yazilip onaylanir
    w = ws[0]
    w.value = 40.0
    w.value_tap.dispatch("on_release")
    pad = top_popup("Ağırlık (kg)")
    assert pad is not None, "sayi tus takimi acilmadi"
    assert find_text(pad, "40", exact=False) is not None, "mevcut deger gorunmeli"
    for k in ("4", "6", ".", "2", "5"):
        pad.number_pad_press(k)                       # ilk tus mevcut degerin yerine gecer
    assert find_text(pad, "46.25") is not None
    pad.number_pad_press(".")                          # ikinci nokta yok sayilir
    pad.number_pad_press("9")                          # 3. ondalik yok sayilir
    assert find_text(pad, "46.25") is not None
    click(find_text(pad, "TAMAM"))
    assert w.value == 46.25, w.value
    assert top_popup("Ağırlık (kg)") is None, "onaylayinca tus takimi kapanmali"

    # sinir disi deger reddedilir (popup acik kalir), geri tusu ve iptal
    w.value_tap.dispatch("on_release")
    pad = top_popup("Ağırlık (kg)")
    for k in ("9", "9", "9"):
        pad.number_pad_press(k)
    click(find_text(pad, "TAMAM"))
    assert top_popup("Ağırlık (kg)") is not None and w.value == 46.25, "500'un ustu reddedilmeli"
    pad.number_pad_press("back"); pad.number_pad_press("back")
    assert find_text(pad, "9") is not None
    click(find_text(pad, "İPTAL"))
    assert top_popup("Ağırlık (kg)") is None and w.value == 46.25, "iptal degeri degistirmemeli"

    # elle girilen deger seti gercekten bu agirlikla ekler (acik kart: Squat)
    w = [x for x in program_screen.walk() if hasattr(x, "value_tap")][0]
    w.value_tap.dispatch("on_release")
    pad = top_popup("Ağırlık (kg)")
    for k in ("5", "2", ".", "5"):
        pad.number_pad_press(k)
    click(find_text(pad, "TAMAM"))
    rep = [x for x in program_screen.walk() if hasattr(x, "value") and not hasattr(x, "value_tap") and hasattr(x, "set_value")][0]
    rep.value = 8
    click(find_all_text(program_screen, "+ SETİ EKLE")[0])
    sets = app.state["activeSession"]["exercises"][0]["sets"]
    assert sets and sets[-1]["weight"] == 52.5 and sets[-1]["reps"] == 8, sets
    program_screen.stop_rest(refresh=False)
    app.state["activeSession"] = None
    app.state["incrementSteps"] = {}

safe("set form: weight +/- is always 0.5 and tapping the value opens the number pad",
     step_weight_stepper_is_always_half_kg_and_accepts_manual_entry)


def _close_popup(title):
    p = top_popup(title)
    if p is not None:
        p.dismiss(animation=False)


def step_goal_selector_changes_default_range_and_rest():
    app.state["activeSession"] = None
    app.state["program"]["days"] = []
    app.state["history"] = []
    app.state["program"]["goal"] = "hypertrophy"
    app.state["settings"]["restSeconds"] = 90
    pop = _open_rules_editor()
    for t in ("HİPERTROFİ", "GÜÇ", "KARMA"):
        assert find_text(pop, t) is not None, f"hedef secici yok: {t}"
    click(find_text(pop, "GÜÇ"))
    assert app.state["program"]["goal"] == "hypertrophy", "Kaydet'e basmadan degismemeli"
    click(find_text(pop, "Kaydet"))
    assert app.state["program"]["goal"] == "strength"
    assert app.state["settings"]["restSeconds"] == 180, "guc hedefinde dinlenme 3:00 olmali"
    assert find_text(plan_screen, "Güç · ", exact=False) is not None, "profil alt satiri hedefi gostermeli"
    # guc hedefinde 6 tekrar = tavan -> hedefsiz harekette artis onerisi
    app.state["history"] = [_hist_session("Squat", [(100, 6)] * 3, 1000, "g1"),
                            _hist_session("Squat", [(100, 6)] * 3, 2000, "g2")]
    core.start_session(app.state)
    core.add_exercise_to_session(app.state, "Squat")
    go("program"); program_screen.render()
    txt = _explain()
    assert "artış zamanı" in txt
    assert "güç hedefinin aralığı 3-6" in txt
    app.state["activeSession"] = None
    pop = _open_rules_editor()
    click(find_text(pop, "HİPERTROFİ"))
    click(find_text(pop, "Kaydet"))
    assert app.state["program"]["goal"] == "hypertrophy" and app.state["settings"]["restSeconds"] == 90
    app.state["history"] = []

safe("program rules: goal selector sets default rep range, rest and suggestions",
     step_goal_selector_changes_default_range_and_rest)


def step_feel_popup_after_finish_is_saved_and_used():
    _FEEL_POPUPS_KEEP[0] = True
    try:
        _feel_popup_body()
    finally:
        _FEEL_POPUPS_KEEP[0] = False


def _feel_popup_body():
    app.state["activeSession"] = None
    app.state["program"]["days"] = []
    app.state["history"] = []
    app.state["settings"]["askFeel"] = True
    _fresh_free_session_with("Squat")
    w, r = _card_steppers(program_screen)[:2]
    w.value, r.value = 80.0, 12
    click(find_text(program_screen, "+ SETİ EKLE"))
    program_screen.stop_rest(refresh=False)
    program_screen.finish_session_ui()
    pop = top_popup("Antrenman nasıldı?")
    assert pop is not None, "antrenman sonu 'Nasildi?' penceresi acilmadi"
    click(find_text(pop, "ÇOK ZORDU"))
    assert top_popup("Antrenman nasıldı?") is None
    assert app.state["history"][0].get("feel") == "hard", app.state["history"][0]
    # "Gec" kaydetmez
    _fresh_free_session_with("Squat")
    w, r = _card_steppers(program_screen)[:2]
    w.value, r.value = 80.0, 12
    click(find_text(program_screen, "+ SETİ EKLE"))
    program_screen.stop_rest(refresh=False)
    program_screen.finish_session_ui()
    pop = top_popup("Antrenman nasıldı?")
    click(find_text(pop, "GEÇ"))
    newest = core._history_newest_first(app.state)[0]
    assert "feel" not in newest
    # ayar kapaliysa sorulmaz
    app.state["settings"]["askFeel"] = False
    _fresh_free_session_with("Squat")
    w, r = _card_steppers(program_screen)[:2]
    w.value, r.value = 80.0, 12
    click(find_text(program_screen, "+ SETİ EKLE"))
    program_screen.stop_rest(refresh=False)
    program_screen.finish_session_ui()
    assert top_popup("Antrenman nasıldı?") is None, "ayar kapaliyken sorulmamali"
    app.state["settings"]["askFeel"] = True
    app.state["history"] = []

safe("finish: 'Nasıldı?' popup saves feel, can be skipped or turned off",
     step_feel_popup_after_finish_is_saved_and_used)


def step_settings_ask_feel_toggle():
    app.state["settings"]["askFeel"] = True
    go("settings"); settings_screen.render()
    click(find_text(settings_screen, "KAPALI"))
    assert app.state["settings"]["askFeel"] is False
    click(find_text(settings_screen, "AÇIK"))
    assert app.state["settings"]["askFeel"] is True

safe("settings: 'Nasıldı?' toggle", step_settings_ask_feel_toggle)


def step_return_and_backoff_texts():
    app.state["activeSession"] = None
    app.state["program"]["days"] = []
    day_ms = 86400000
    old = core.now_ms() - 20 * day_ms
    app.state["history"] = [_hist_session("Squat", [(100, 10)] * 3, old, "r1")]
    core.start_session(app.state)
    core.add_exercise_to_session(app.state, "Squat")
    go("program"); program_screen.render()
    assert find_text(program_screen, "HAFİF BAŞLA") is not None
    assert "20 gündür yapmadın" in _explain()
    assert _card_steppers(program_screen)[0].value == 95.0
    app.state["activeSession"] = None
    app.state["history"] = [_hist_session("Row", [(60, 9)] * 3, 1000 + i, f"b{i}") for i in range(4)]
    core.start_session(app.state)
    core.add_exercise_to_session(app.state, "Row")
    program_screen.render()
    assert find_text(program_screen, "HAFİFLE", exact=False) is not None
    assert "yeni en iyi yok" in _explain()
    assert _card_steppers(program_screen)[0].value == 52.5
    app.state["activeSession"] = None
    app.state["history"] = []

safe("suggestion: return-after-break and backoff texts + weights", step_return_and_backoff_texts)


def _gs(name, sets, days_ago, sid, deload=False, extra=None):
    now = core.now_ms()
    exs = [{"name": name, "sets": [{"weight": w, "reps": r} for w, r in sets]}]
    for n2, s2 in (extra or []):
        exs.append({"name": n2, "sets": [{"weight": w, "reps": r} for w, r in s2]})
    return {"id": sid, "startedAt": now - int(days_ago * 86400000), "isDeload": deload,
            "dayId": None, "dayName": None, "note": "", "exercises": exs}


def step_gelisim_screen_shows_volume_progress_and_prs():
    from shared import WeeklyBarChart
    app.state["activeSession"] = None
    app.state["program"]["days"] = []
    app.state["program"]["goal"] = "hypertrophy"
    app.state["settings"].pop("deloadSnoozeUntil", None)
    app.state["muscleGroups"]["Squat"] = ["Bacak"]
    app.state["muscleGroups"]["Bench Press"] = ["Göğüs"]
    app.state["history"] = [
        _gs("Squat", [(100 + 2.5 * i, 8)] * 3, 10 - 2 * i, f"q{i}",
            extra=[("Bench Press", [(80, 9)] * 3)]) for i in range(4)]
    assert root._nav_tabs.get("report") is not None
    assert _norm(root._nav_tabs["report"][1].text) == "GELİŞİM", "sekme adi GELİŞİM olmali"
    report_screen.tab = "exercises"
    go("report"); report_screen.on_pre_enter()
    # varsayilan sekme: Hareketler (eski Hareketler sekmesi buraya tasindi)
    assert find_text(report_screen, "gelişiyor", exact=False) is not None, "Squat gelisiyor olmali"
    assert find_text(report_screen, "duraklama", exact=False) is not None, "Bench Press duraklamada olmali"
    assert find_text(report_screen, "KAS GRUBU HACMİ · SON 7 GÜN") is None, "hacim kendi sekmesinde"
    click(report_screen._tab_buttons["volume"])
    assert report_screen.tab == "volume"
    assert find_text(report_screen, "KAS GRUBU HACMİ · SON 7 GÜN") is not None
    assert find_text(report_screen, "6 set · az", exact=False) is not None, "son 7 gunde 2 antrenman x 3 set = 6 (az)"
    click(report_screen._tab_buttons["prs"])
    assert find_text(report_screen, "SON REKORLAR") is not None
    assert find_text(report_screen, "107.5kg") is not None, "son rekor listede olmali"
    click(report_screen._tab_buttons["exercises"])
    # hareket satirina dokununca 1TM grafigi
    row = [w for w in report_screen.walk() if getattr(w, "progress_name", None) == "Squat"][0]
    row.dispatch("on_release")
    pop = top_popup("Squat")
    assert pop is not None, "hareket gelisim penceresi acilmadi"
    charts = [w for w in pop.walk() if isinstance(w, WeeklyBarChart)]
    assert len(charts) == 1 and len(charts[0].children) == 4
    assert find_text(pop, "Durum: gelişiyor", exact=False) is not None
    click(find_text(pop, "KAPAT"))
    assert top_popup("Squat") is None
    # ad / artis adimi duzenleme Gelisim'den acilir
    row = [w for w in report_screen.walk() if getattr(w, "progress_name", None) == "Squat"][0]
    row.dispatch("on_release")
    click(find_text(top_popup("Squat"), "Ad / artış adımı"))
    assert top_popup("Squat") is None
    ed = top_popup("Hareketi Düzenle")
    assert ed is not None, "hareket duzenleme penceresi acilmadi"
    click(find_text(ed, "Vazgeç"))
    assert top_popup("Hareketi Düzenle") is None
    app.state["history"] = []

safe("gelişim: volume (last 7 days), exercise progress + detail chart, recent PRs",
     step_gelisim_screen_shows_volume_progress_and_prs)


def step_deload_banner_and_snooze():
    app.state["activeSession"] = None
    app.state["program"]["days"] = []
    app.state["settings"].pop("deloadSnoozeUntil", None)
    app.state["history"] = [_gs("Squat", [(100, 8)] * 3, 7 * w + 1, f"d{w}") for w in range(6)]
    go("program"); program_screen.render()
    assert find_text(program_screen, "DELOAD ZAMANI") is not None, "program ekraninda deload uyarisi yok"
    assert find_text(program_screen, "6 haftadır deload yapmadın", exact=False) is not None
    go("report"); report_screen.on_pre_enter()
    assert find_text(report_screen, "DELOAD ZAMANI") is not None
    click(find_text(report_screen, "BU HAFTA DEĞİL"))
    assert app.state["settings"].get("deloadSnoozeUntil", 0) > core.now_ms()
    assert find_text(report_screen, "DELOAD ZAMANI") is None, "ertelenince kart kalkmali"
    go("program"); program_screen.render()
    assert find_text(program_screen, "DELOAD ZAMANI") is None
    # deload yapilinca uyari kalkar
    app.state["settings"].pop("deloadSnoozeUntil", None)
    app.state["history"].append(_gs("Squat", [(60, 8)] * 2, 1, "dl", deload=True))
    program_screen.render()
    assert find_text(program_screen, "DELOAD ZAMANI") is None
    app.state["history"] = []

safe("deload: banner on program + gelişim, snooze, cleared after deload", step_deload_banner_and_snooze)


def step_focused_workout_accordion_and_auto_advance():
    app.state["activeSession"] = None
    app.state["program"]["days"] = []
    app.state["history"] = []
    day = core.add_program_day(app.state)
    for n in ("Squat", "Leg Press", "Calf Raise"):
        core.set_day_exercise_target(app.state, day["id"], n, target_sets=2, target_reps_min=8, target_reps_max=12)
    core.start_session(app.state, day["id"])
    program_screen._open_name = None
    go("program"); program_screen.render()
    cards = program_screen._cards
    assert cards["Squat"].expanded and not cards["Leg Press"].expanded and not cards["Calf Raise"].expanded, \
        "sadece ilk hareket acik olmali"
    assert len(find_all_text(program_screen, "+ SETİ EKLE")) == 1, "tek set ekleme formu olmali"
    assert find_text(program_screen, "0/2 set") is not None, "kapali kartta set durumu gorunmeli"
    assert find_text(program_screen, "0/3 hareket tamam", exact=False) is not None
    # dinlenme seridi bosta gizli
    assert program_screen._rest_bar.height == 0 and program_screen.rest_mode() == "idle"

    # kapali karta dokununca o acilir, digeri kapanir
    program_screen._cards["Calf Raise"].collapsed_row.dispatch("on_release")
    assert program_screen._cards["Calf Raise"].expanded and not program_screen._cards["Squat"].expanded
    program_screen.open_exercise("Squat")

    # Squat'in 2 hedef setini bitirince siradaki (Leg Press) kendiliginden acilir
    for _ in range(2):
        w, r = _card_steppers(program_screen)[:2]
        w.value, r.value = 100.0, 8
        click(find_text(program_screen, "+ SETİ EKLE"))
    assert program_screen._open_name == "Leg Press", program_screen._open_name
    assert program_screen._cards["Leg Press"].expanded
    done_lbl = find_text(program_screen, "2/2")
    assert done_lbl is not None, "biten hareket kapali kartta 2/2 gostermeli"
    import shared as sh
    assert tuple(done_lbl.color) == tuple(sh.ACCENT), "biten hareketin sayaci vurgulu olmali"
    assert find_text(program_screen, "1/3 hareket tamam", exact=False) is not None
    # calisma seti sonrasi dinlenme seridi gorunur
    assert program_screen.rest_mode() == "running" and program_screen._rest_bar.height > 0
    click(find_text(program_screen, "ATLA"))
    assert program_screen._rest_bar.height == 0

    # bitirince ozet: tonaj ve set sayisi
    _FEEL_POPUPS_KEEP[0] = True
    try:
        program_screen.finish_session_ui()
        pop = top_popup("Antrenman nasıldı?")
        assert pop is not None
        assert find_text(pop, "1600kg · 2 set", exact=False) is not None, "bitis ozeti yok"
        pop.dismiss(animation=False)
    finally:
        _FEEL_POPUPS_KEEP[0] = False
    app.state["history"] = []

safe("workout: one exercise open at a time, auto-advance, hidden rest bar, finish summary",
     step_focused_workout_accordion_and_auto_advance)


def step_planner_is_simple_and_deload_strip_opens_info():
    app.state["activeSession"] = None
    app.state["program"]["days"] = []
    app.state["settings"].pop("deloadSnoozeUntil", None)
    core.add_program_day(app.state)
    app.state["history"] = [_gs("Squat", [(100, 8)] * 3, 7 * w + 1, f"p{w}") for w in range(6)]
    plan_screen.edit_mode = False
    go("plan"); plan_screen.render()
    assert find_text(plan_screen, "HİPERTROFİ") is None, "hedef secimi Kurallari duzenle penceresinde"
    assert find_text(plan_screen, "Hipertrofi · ", exact=False) is not None, "profil alt satiri yok"
    assert find_text(plan_screen, "Günü sil") is None, "silme sadece Duzenle modunda"
    program_screen._deload_strip.dispatch("on_release")
    pop = top_popup("Deload zamanı")
    assert pop is not None, "deload aciklama penceresi acilmadi"
    click(find_text(pop, "BU HAFTA DEĞİL"))
    assert top_popup("Deload zamanı") is None
    assert app.state["settings"].get("deloadSnoozeUntil", 0) > core.now_ms()
    assert find_text(plan_screen, "DELOAD ZAMANI") is None
    plan_screen.edit_mode = True
    plan_screen.render()
    assert find_text(plan_screen, "Günü sil") is not None
    plan_screen.edit_mode = False
    app.state["history"] = []
    app.state["settings"].pop("deloadSnoozeUntil", None)

safe("planner: simple view, deload strip -> info popup -> snooze", step_planner_is_simple_and_deload_strip_opens_info)


def step_nav_has_five_tabs_with_icons():
    from shared import LineIcon
    root = app.root_widget
    assert list(root._nav_tabs.keys()) == ["program", "plan", "history", "report", "settings"]
    names = [_norm(root._nav_tabs[k][1].text) for k in root._nav_tabs]
    assert names == ["BUGÜN", "PROGRAM", "GEÇMİŞ", "GELİŞİM", "AYARLAR"], names
    for k, (_pill, _lbl, icon) in root._nav_tabs.items():
        assert isinstance(icon, LineIcon) and icon.kind != "none", k

safe("nav: five tabs (Bugün/Program/Geçmiş/Gelişim/Ayarlar) with icons", step_nav_has_five_tabs_with_icons)


def _option(popup, title):
    rows = [w for w in popup.walk() if getattr(w, "option_title", None) == title]
    assert rows, f"secenek yok: {title}"
    rows[0].dispatch("on_release")


def step_wizard_creates_program_and_today_starts_it():
    import copy
    saved = {k: copy.deepcopy(app.state.get(k)) for k in ("program", "programLibrary", "history", "activeSession")}
    try:
        app.state["activeSession"] = None
        app.state["history"] = [_gs("Squat", [(100, 8)] * 3, 2, "w1")]
        app.state["program"]["days"] = []
        old_id = core.active_program_id(app.state)
        n_lib = len(app.state.get("programLibrary", []))
        go("program"); program_screen.render()
        assert find_text(program_screen, "Programını oluştur") is not None, "bos programda olustur karti yok"
        click(find_text(program_screen, "Program oluştur"))
        pop = top_popup("Yeni program")
        assert pop is not None, "sihirbaz acilmadi"
        assert find_text(pop, "Adım 1/3") is not None
        _option(pop, "Güç")
        click(find_text(pop, "Devam"))
        assert find_text(pop, "Adım 2/3") is not None
        _option(pop, "Üst / Alt")
        click(find_text(pop, "Devam"))
        assert find_text(pop, "Adım 3/3") is not None
        assert find_text(pop, "Üst A") is not None and find_text(pop, "Alt B") is not None
        assert find_text(pop, "4×3-6", exact=False) is not None, "guc hedefinde ana hareket 4x3-6"
        click(find_text(pop, "Geri"))
        assert find_text(pop, "Adım 2/3") is not None, "Geri bir onceki adima donmeli"
        click(find_text(pop, "Devam"))
        click(find_text(pop, "Programı oluştur"))
        assert top_popup("Yeni program") is None
        prog = app.state["program"]
        assert prog["id"] != old_id and prog["goal"] == "strength" and prog["split"] == "upperlower"
        assert [d["name"] for d in prog["days"]] == ["Üst A", "Alt A", "Üst B", "Alt B"]
        assert prog["daysPerWeek"] == 4
        assert len(app.state["programLibrary"]) == n_lib + 1, "eski program kutuphaneye gecmeli"
        assert any(p["id"] == old_id for p in app.state["programLibrary"])
        assert len(app.state["history"]) == 1, "gecmis program degisince silinmemeli"
        # Bugun ekrani yeni programin siradaki gununu gosterir
        go("program"); program_screen.render()
        assert find_text(program_screen, "Sıradaki antrenman") is not None
        assert find_text(program_screen, "Üst A") is not None
        assert find_text(program_screen, "Bench Press", exact=False) is not None
        assert find_text(program_screen, "0 / 4 antrenman", exact=False) is not None or \
            find_text(program_screen, "/ 4 antrenman", exact=False) is not None, "haftalik hedef 4 gun"
        click(find_text(program_screen, "Antrenmanı başlat"))
        sess = app.state["activeSession"]
        assert sess is not None and sess["dayId"] == prog["days"][0]["id"]
        assert sess["exercises"][0]["name"] == "Bench Press"
        # antrenman surerken program degistirilemez
        go("plan"); plan_screen.render()
        pp = plan_screen.open_programs()
        other = [w for w in pp.walk() if getattr(w, "program_id", None) == old_id][0]
        other.dispatch("on_release")
        assert app.state["program"]["id"] == prog["id"], "seans sirasinda aktif program degismemeli"
        pp.dismiss(animation=False)
        app.state["activeSession"] = None
    finally:
        for k, v in saved.items():
            app.state[k] = v
        for p_ in list(Window.children):
            if isinstance(p_, Popup):
                p_.dismiss(animation=False)

safe("wizard: 3 steps create program, old one kept, Today shows & starts next day",
     step_wizard_creates_program_and_today_starts_it)


def step_programs_popup_activate_duplicate_rename_delete():
    import copy
    saved = {k: copy.deepcopy(app.state.get(k)) for k in ("program", "programLibrary", "history", "activeSession")}
    try:
        app.state["activeSession"] = None
        app.state["history"] = [_gs("Squat", [(100, 8)] * 3, 2, "x1")]
        app.state["programLibrary"] = []
        a = core.create_program(app.state, "Program A", "hypertrophy", "full", 3)
        b = core.create_program(app.state, "Program B", "strength", "upperlower", 4)
        assert app.state["program"]["id"] == b["id"]
        go("plan"); plan_screen.render()
        assert find_text(plan_screen, "Program B") is not None
        click(find_text(plan_screen, "Programlar"))
        pp = top_popup("Programlar")
        assert pp is not None
        ids = [w.program_id for w in pp.walk() if getattr(w, "program_id", None)]
        assert a["id"] in ids and b["id"] in ids
        # A'ya dokun -> aktif olur, B kutuphaneye gecer (gunleri korunur)
        [w for w in pp.walk() if getattr(w, "program_id", None) == a["id"]][0].dispatch("on_release")
        assert top_popup("Programlar") is None
        assert app.state["program"]["id"] == a["id"]
        lib_b = [p for p in app.state["programLibrary"] if p["id"] == b["id"]][0]
        assert len(lib_b["days"]) == 4, "pasif program gunlerini korumali"
        assert find_text(plan_screen, "Program A") is not None
        # Kopyala
        n_before = len(core.all_programs(app.state))
        pp = plan_screen.open_programs()
        click(find_text(pp, "Kopyala"))
        assert len(core.all_programs(app.state)) == n_before + 1
        pp = top_popup("Programlar")
        assert pp is not None, "kopyalama sonrasi liste yenilenmeli"
        pp.dismiss(animation=False)
        # Adini degistir
        rp = plan_screen.open_rename_program()
        from kivy.uix.textinput import TextInput
        [w for w in rp.walk() if isinstance(w, TextInput)][0].text = "Yaz programı"
        click(find_text(rp, "Kaydet"))
        assert app.state["program"]["name"] == "Yaz programı"
        assert find_text(plan_screen, "Yaz programı") is not None
        # Pasif programi sil (onayli)
        pp = plan_screen.open_programs()
        row_b = [w for w in pp.walk() if getattr(w, "program_id", None) == b["id"]][0]
        click([w for w in row_b.walk(restrict=True) if getattr(w, "text", None) == "Sil"][0])
        cd = top_popup("Programı Sil")
        assert cd is not None, "silme onayi sorulmali"
        assert any(p["id"] == b["id"] for p, _ in core.all_programs(app.state)), "onaysiz silinmemeli"
        click(find_text(cd, "Sil"))
        assert not any(p["id"] == b["id"] for p, _ in core.all_programs(app.state))
        # aktif programin satirinda Sil yok
        pp = top_popup("Programlar")
        row_a = [w for w in pp.walk() if getattr(w, "program_id", None) == a["id"]][0]
        assert not [w for w in row_a.walk(restrict=True) if getattr(w, "text", None) == "Sil"], "aktif program silinemez"
        pp.dismiss(animation=False)
        assert len(app.state["history"]) == 1, "program islemleri gecmisi etkilememeli"
    finally:
        for k, v in saved.items():
            app.state[k] = v
        for p_ in list(Window.children):
            if isinstance(p_, Popup):
                p_.dismiss(animation=False)

safe("programs: activate / duplicate / rename / delete (with confirm), history untouched",
     step_programs_popup_activate_duplicate_rename_delete)


def step_upcoming_workouts_preview():
    import copy
    saved = {k: copy.deepcopy(app.state.get(k)) for k in ("program", "programLibrary", "history", "activeSession")}
    try:
        app.state["activeSession"] = None
        app.state["history"] = []
        core.create_program(app.state, "Önizleme", "strength", "upperlower", 4)
        days = app.state["program"]["days"]
        bench = next(e for e in days[0]["exercises"] if e["name"] == "Bench Press")
        days[0]["exercises"].append({"name": "Pull-up", "targetSets": 4, "targetRepsMin": 5, "targetRepsMax": 8})
        # Ust A iki kez tavanda yapildi -> Ust A haftanin 4. antrenmani, Bench'te artis
        for i, t in enumerate((5, 2)):
            app.state["history"].append({
                "id": f"u{i}", "startedAt": core.now_ms() - t * 86400000, "dayId": days[0]["id"],
                "dayName": days[0]["name"],
                "exercises": [{"name": "Bench Press",
                               "sets": [{"weight": 80, "reps": bench["targetRepsMax"]}] * bench["targetSets"]},
                              {"name": "Pull-up", "sets": [{"weight": 0, "reps": 5}] * 4}]})
        go("program"); program_screen.render()
        assert find_text(program_screen, "SONRAKİ ANTRENMANLAR") is not None
        rows = program_screen._upcoming_rows
        assert [r.upcoming_order for r in rows] == [2, 3, 4], "hero disinda haftanin kalan 3 antrenmani"
        assert find_text(program_screen, "1 artış", exact=False) is not None, "Ust A satirinda artis sayisi"
        before = copy.deepcopy(app.state["history"])
        rows[2].dispatch("on_release")
        pop = top_popup("4. antrenman · Üst A")
        assert pop is not None, "onizleme penceresi acilmadi"
        blk = [w for w in pop.walk() if getattr(w, "upcoming_name", None) == "Bench Press"][0]
        assert find_text(blk, "80kg → ", exact=False) is not None, "son agirliktan onerilen agirliga ok"
        assert find_text(blk, "ARTIR", exact=False) is not None
        assert find_text(blk, "Artış zamanı", exact=False) is not None
        pu = [w for w in pop.walk() if getattr(w, "upcoming_name", None) == "Pull-up"][0]
        assert find_text(pu, "vücut ağırlığı") is not None
        new_blk = [w for w in pop.walk() if getattr(w, "upcoming_name", None) == "Barbell Row"][0]
        assert find_text(new_blk, "İLK KEZ") is not None
        # gezinme
        program_screen._upcoming_popup["move"](-1)
        assert pop.title == "3. antrenman · Alt B"
        program_screen._upcoming_popup["move"](-5)
        assert pop.title.startswith("1. antrenman")
        program_screen._upcoming_popup["move"](1)
        assert app.state["history"] == before, "onizleme veri degistirmemeli"
        assert app.state["activeSession"] is None
        click(find_text(pop, "Başlat"))
        assert pop not in Window.children, "Başlat pencereyi kapatmali"
        assert app.state["activeSession"]["dayId"] == days[2]["id"], "Başlat gosterilen gunu (2. = Ust B) baslatmali"
        app.state["activeSession"] = None
    finally:
        for k, v in saved.items():
            app.state[k] = v
        for p_ in list(Window.children):
            if isinstance(p_, Popup):
                p_.dismiss(animation=False)

safe("upcoming: Today lists next workouts, preview shows suggestions, navigates, starts",
     step_upcoming_workouts_preview)


print()
print("=" * 60)
if errors:
    print(f"{len(errors)} STEP(S) FAILED:")
    for name, e in errors:
        print(f" - {name}: {e!r}")
    sys.exit(1)
else:
    print("ALL STEPS PASSED")
