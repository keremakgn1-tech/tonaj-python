"""
TONAJ - ekranlar arasinda PAYLASILAN yardimcilar.

KOK NEDEN (Task 18 - kod incelemesinde bulundu): main.py TUM uygulamayi
(5 ekran + App/RootWidget bootstrap + butun kucuk widget fabrikalarini)
TEK ~2000 satirlik dosyada tutuyordu - bir ekranda (orn. Ayarlar) yapilan
degisiklik icin dogru yeri bulmak, hic ilgisi olmayan bin(lerce) satir
arasinda gezinmek gerektiriyordu, ayni renk/boyut sabitleri her ekranda
TEKRAR TANIMLANMA riski tasiyordu.

DUZELTME: main.py, her ekranin kendi dosyasina (screens/program.py,
screens/history.py, screens/library.py, screens/report.py,
screens/settings.py) BOLUNDU; bu dosya da HEPSININ ORTAK kullandigi
seyleri (renk sabitleri, dp()/sp_() ile calisan kucuk widget fabrikalari,
birim donusum yardimcilari) barindiriyor - boylece bir davranis
degisikligi TEK yerden yapilabiliyor. Bu SAF bir tasima (pure refactor) -
davranis/gorunum HICBIR sekilde degismedi, kod sadece farkli dosyalara
yeniden dagitildi.

NOT (APP_VERSION/BUILD_STAMP/get_data_path burada DEGIL): bunlar bilerek
main.py'de birakildi - .github/workflows/build-apk.yml, derleme oncesi
main.py DOSYASININ ICERIGINDE "__BUILD_STAMP__" arayip yerine gercek
commit/zaman damgasini yaziyor (sed -i main.py); o script'in main.py
disinda baska bir dosyaya bakmasi gerekmiyor, o yuzden BUILD_STAMP tanimi
main.py'de kalmali. get_data_path() de main.py'nin kendi TonajApp/
_CrashSaveHandler'i disinda kullanilmadigi icin orada birakildi (ayrica
tests/smoke_test.py main.get_data_path'i doğrudan monkeypatch'liyor -
tanim main.py'de olmayi surdurdukce bu calismaya devam eder).
"""
import os
import re
from kivy.core.text import LabelBase

_FONT_DIR = os.path.dirname(os.path.abspath(__file__))


def _f(name):
    return os.path.join(_FONT_DIR, name)


# Orijinal web uygulamasinin tipografi kimligi: Oswald (baslik/wordmark),
# Inter (govde metni), Space Mono (rakam/veri). Ucu de Turkce karakterleri
# (ğ ş ı İ ö ü ç) tam destekliyor - kaydetmeden once dogrulandi.
# 'Roboto' Kivy'nin TUM widget'larinin varsayilan font adi oldugu icin, onu
# Inter'e cevirmek butun uygulamayi tek satirla Inter'e gecirir.
LabelBase.register(name="Roboto", fn_regular=_f("Inter-Regular.ttf"), fn_bold=_f("Inter-SemiBold.ttf"))
LabelBase.register(name="Oswald", fn_regular=_f("Oswald-Bold.ttf"), fn_bold=_f("Oswald-Bold.ttf"))
LabelBase.register(name="SpaceMono", fn_regular=_f("SpaceMono-Regular.ttf"), fn_bold=_f("SpaceMono-Bold.ttf"))

from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.widget import Widget
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.popup import Popup
from kivy.uix.textinput import TextInput
from kivy.graphics import Color, RoundedRectangle, Line
from kivy.properties import NumericProperty, BooleanProperty, ListProperty, StringProperty
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.recycleview.views import RecycleDataViewBehavior
from kivy.metrics import dp
from kivy.clock import Clock

import core

# ---------------------------------------------------------------------------
# Renk paleti (mevcut web uygulamasiyla ayni: koyu + limon yesili vurgu)
# ---------------------------------------------------------------------------
# Mavi tema (kullanicinin onizlemeden sectigi): koyu, sakin yuzeyler + tek vurgu.
BG = (0x0F/255, 0x10/255, 0x12/255, 1)
CARD = (0x17/255, 0x19/255, 0x1C/255, 1)
CARD2 = (0x1C/255, 0x1E/255, 0x22/255, 1)
RAISED = (0x20/255, 0x23/255, 0x28/255, 1)
BORDER = (0x2A/255, 0x2D/255, 0x33/255, 1)
DIVIDER = (0x34/255, 0x38/255, 0x40/255, 1)  # satir ayirici - BORDER'dan biraz daha secilebilir
TEXT = (0xF4/255, 0xF4/255, 0xF1/255, 1)
MUTED = (0xA4/255, 0xA7/255, 0xAD/255, 1)
FAINT = (0x75/255, 0x78/255, 0x7F/255, 1)
ACCENT = (0x5A/255, 0xA9/255, 0xFF/255, 1)
ACCENT_DARK = (0x06/255, 0x12/255, 0x1F/255, 1)
DANGER = (0xF0/255, 0x6A/255, 0x5E/255, 1)
STEEL = (0x8D/255, 0xB0/255, 0xE6/255, 1)

# KOK NEDEN (Task 19 - kod incelemesinde bulundu - "tekrarlanan ham renk
# tuple'lari"): (0, 0, 0, 0) (seffaf zemin) ve (0.07, 0.08, 0.06, 1) (ACCENT
# zemin uzerindeki koyu metin) gibi renkler, isimli bir sabit yerine HER
# kullanim yerinde ayri ayri ham tuple olarak yaziliyordu - bir gun bu renk
# degismesi gerekse (orn. seffafligi hafifce degistirmek) TUM kullanim
# yerlerini tek tek bulup degistirmek gerekirdi, biri unutulursa tutarsizlik
# olusurdu. Isimli sabitlere tasindi.
TRANSPARENT = (0, 0, 0, 0)
# Secili durum (secili birim/sekme/ayar dugmesi): vurgu rengi SADECE "simdi bunu yap"
# eylemleri (Set Ekle, Kaydet, Bitir), PR ve "artis zamani" icin; secili durumlar
# sakin, acik gri bir dolguyla gosterilir.
SELECTED = (0x23/255, 0x33/255, 0x45/255, 1)   # vurgu renginin kart uzerindeki yumusak hali
ACCENT_SOFT = SELECTED
ACTION_QUIET = RAISED   # ikincil eylem dugmesi (dinlenme -15/+15/Atla, Geri al) dolgusu
ACCENT_TEXT = ACCENT_DARK
RADIUS = 14  # dugme/kutu kose yaricapi (dp)

# Acilir pencereler (Popup) temaya uysun: Kivy'nin varsayilan mavi ayirici cizgisi
# yerine sessiz kenarlik rengi, baslik Oswald.
from kivy.lang import Builder as _Builder  # noqa: E402
_Builder.load_string(f"""
<-RButton>:
    canvas.before:
        Color:
            rgba: (0, 0, 0, 0) if self.outline else ((self.background_color[0] * 0.82, self.background_color[1] * 0.82, self.background_color[2] * 0.82, self.background_color[3]) if self.state == "down" else self.background_color)
        RoundedRectangle:
            pos: self.pos
            size: self.size
            radius: [self.radius]
        Color:
            rgba: (self.border_color if self.outline else (0, 0, 0, 0)) if self.state == "normal" else {list(DIVIDER)}
        Line:
            rounded_rectangle: (self.x + 0.75, self.y + 0.75, self.width - 1.5, self.height - 1.5, self.radius)
            width: 1.15
    canvas:
        Color:
            rgba: (1, 1, 1, 1) if not self.disabled else (1, 1, 1, 0.4)
        Rectangle:
            texture: self.texture
            size: self.texture_size
            pos: int(self.center_x - self.texture_size[0] / 2.), int(self.center_y - self.texture_size[1] / 2.)
<Popup>:
    separator_color: {list(BORDER)}
    separator_height: dp(1)
    title_font: "Oswald"
    title_size: "18sp"
    title_color: {list(TEXT)}
""")  # ACCENT (limon yeşili) zemin üzerindeki koyu metin rengi - styled_button() varsayılanı

# KOK NEDEN (Task 19 - kod incelemesinde bulundu - "tutarsiz ikon-buton dp()
# sihirli sayilari"): satir ici kucuk "ikon" butonlari (gun sirasi ↑/↓,
# kopyala, sil/×...) dp(24)/dp(26)/dp(28) gibi birbirinden farkli, ozel-durum
# boyutlarda yaziliyordu - bunlarin bir kismi onerilen ASGARI dokunma hedefi
# (~dp(32)) ALTINDA kaliyordu, parmakla isabetli dokunmayi zorlastiriyordu.
# Butun kare ikon butonlari bu TEK isimli sabite yakinsatildi (dp(32) minimum).
ICON_BTN_SIZE = dp(32)


# ---------------------------------------------------------------------------
# Birim sistemi (kg / lb)
# ---------------------------------------------------------------------------
# ONEMLI: Depoda (kaydedilen JSON'da) agirlik HER ZAMAN kg olarak tutulur -
# gecmis, hedefler, PR'lar, oneriler... hepsi kg. "lb" sadece bir GORUNUM
# tercihi: kullanici Ayarlar'dan lb secerse, sadece EKRANDA gosterilen sayilar
# ve kullanicinin YENI girdigi sayilarin depoya yazilmadan once kg'ye
# cevrilmesi degisir. Bu sayede birim degistirmek eski verileri BOZMAZ/
# yeniden yorumlamaz - her zaman ayni kg degerleri kalir, sadece farkli
# bir cetvelle gosterilir.
KG_PER_LB = 0.45359237


def weight_unit():
    try:
        app = App.get_running_app()
        return (app.state.get("settings") or {}).get("weightUnit", "kg")
    except Exception:
        return "kg"


def to_display_weight(kg_value):
    """Kg olarak saklanan bir degeri, kullanicinin sectigi birimde (sayi
    olarak) dondurur - ekranda gosterme icin."""
    if kg_value is None:
        return None
    return kg_value / KG_PER_LB if weight_unit() == "lb" else kg_value


def round_display_weight(v):
    """lb modunda ham donusum (100kg -> 220.462lb) yerine en yakin 0.5 lb'yi
    gosterir; kg modunda degeri aynen birakir."""
    if v is None:
        return None
    return round(v * 2) / 2 if weight_unit() == "lb" else v


def to_storage_kg(display_value):
    """Kullanicinin (secili birimde) girdigi bir sayiyi, depoya yazilacak
    kg degerine cevirir."""
    if display_value is None:
        return None
    return display_value * KG_PER_LB if weight_unit() == "lb" else display_value


def fmt_weight(kg_value, decimals=True):
    """Kg olarak saklanan bir degeri '70kg' / '154.3lb' gibi, birimiyle
    birlikte hazir bir gosterim metnine cevirir."""
    if kg_value is None:
        return ""
    v = to_display_weight(kg_value)
    return f"{v:g}{weight_unit()}"


def bg_rect(widget, color, radius=None):
    with widget.canvas.before:
        col = Color(*color)
        rect = RoundedRectangle(pos=widget.pos, size=widget.size, radius=[dp(10) if radius is None else radius])
    def upd(*_):
        rect.pos = widget.pos
        rect.size = widget.size
    widget.bind(pos=upd, size=upd)
    return col


def fit_popup_to_content(popup, content, extra=None, min_height=None, max_height_frac=0.9):
    """
    KOK NEDEN ("Hedef" ekranindaki orantisiz/bos gorunum): bazi popup'larin
    icerigi (content) sabit yukseklikli (size_hint_y=None) widget'lardan
    olusuyordu AMA content'in kendisi size_hint_y=None DEGILDI - yani content,
    Popup'un ayrilan (orn. ekranin %85'i kadar) alanini doldurmaya calisiyordu.
    Kivy'nin BoxLayout'u boyle bir durumda (hicbir cocuk esnemedigi icin) tum
    icerigi popup'un ALT kismina yigiyor ve bosluk EN USTTE kaliyor - kullanicinin
    gordugu "1. satirdan sonra kocaman bos alan, alanlar en altta" goruntusu
    tam olarak buydu.

    COZUM: content'i size_hint_y=None yapip minimum_height'ina bagliyoruz (kodun
    baska yerlerinde zaten kullanilan standart desen), sonra bu fonksiyonla
    Popup'un kendi yuksekligini content'in gercek ihtiyaci kadar (+ baslik
    cubugu/kenar bosluklari icin bir pay) ayarliyoruz - boylece popup da
    icerigi kadar kompakt gorunuyor, bos alan kalmiyor.

    KOK NEDEN 2 (kullanicidan gelen GERCEK hata - Hedef popup'i, arama
    kutusuyla hareket secilince, gunun geri kalan kartlariyla KALICI olarak
    ust uste binmis/yanlis boyutlu goruntulendi, "bu sorun yeniden geri
    geldi" diye bildirildi): cap = Window.height * max_height_frac SATIRI,
    fit_popup_to_content() CAGRILDIGI ANDAKI Window.height degerini
    kullaniyordu - SADECE O ANLIK. _build_exercise_picker()'daki arama
    kutusu + klavye akisinda (bkz. oradaki KOK NEDEN 2/3 notlari), Hedef
    popup'i acilmadan once Window'un klavye kapanip TAM yuksekligine
    donmesini BEKLEYEN ozel bir mantik VAR - ama gercek cihazlarda pencere
    yeniden boyutlandirma bazen tek bir sicramada degil, ARA KARELERLE
    (kismen kuculup tekrar tam boya donen) gerceklesebiliyor; bekleme
    mantigimizin "Window.height >= full_window_height - dp(2)" kontrolu
    boyle bir ARA karede erken/yanlislikla tetiklenirse, fit_popup_to_content
    HALA kuculmus bir Window.height'e gore cap hesaplayip popup'i OLMASI
    GEREKENDEN KUCUK sabitliyordu - content.minimum_height DEGISMEDIGI
    surece (ki degismez, icerik ayni kaldi) bu yanlis boyut BIR DAHA HIC
    DUZELMIYORDU (yalnizca content.bind(minimum_height=update) VARDI,
    Window boyutu tekrar tam boyuna donse bile update() BIR DAHA
    CAGRILMIYORDU). Sonuc: popup kalici olarak yanlis/kucuk boyutta
    aciliyor, ustunde/altinda arka plandaki (gunun diger hareket
    satirlari, SIRADA rozeti vb.) icerik surekli gorunur kaliyordu -
    yalnizca gecici bir "kayma" degil, KAPANMADAN kalici bir yanlis
    boyuttu. Standalone bir tani script'iyle dogrulandi: Window kucultulup
    fit_popup_to_content cagrilinca popup.height kucuk bir degere
    sabitleniyor, Window sonradan tam boyuna donse BILE popup.height HIC
    degismiyordu.

    DUZELTME: update() artik SADECE content.minimum_height degisince degil,
    Window'un kendi 'size' ozelligi her degistiginde de (ör. klavye kapanip
    pencere tam yuksekligine donunce) YENIDEN calisiyor - boylece popup'in
    boyutu, ne zaman olusturulmus olursa olsun, Window'un GERCEK/GUNCEL
    boyutuna gore SURDUREBILIR sekilde dogru kaliyor. Bu, yukaridaki
    Window.on_resize-bekleme mantigini GEREKSIZ kilmiyor (o hala erken
    acilmayi ONLEMEYE calisan ilk savunma hatti) ama artik o mantik
    herhangi bir sebeple erken/yanlis tetiklense BILE, bu ikinci savunma
    hatti popup'i kalici olarak yanlis boyutta birakmiyor.
    """
    if extra is None:
        extra = dp(72)  # Popup'un kendi baslik cubugu + ayirici + kenar boslugu payi
    if min_height is None:
        min_height = dp(120)

    from kivy.core.window import Window as _W

    def update(*_):
        target = content.height + extra
        cap = _W.height * max_height_frac
        popup.height = max(min_height, min(target, cap))

    def on_popup_dismiss(*_):
        # Popup kapaninca Window'a kalici bir baglanti birakmayalim -
        # aksi halde her acilan/kapanan Hedef/onay popup'i icin _W.bind
        # birikip (hicbir zaman unbind edilmeyen) bir "sizinti" olustururdu.
        _W.unbind(size=update)

    content.bind(minimum_height=update)
    _W.bind(size=update)
    popup.bind(on_dismiss=on_popup_dismiss)
    update()


def confirm_dialog(title, message, on_confirm, confirm_text="Evet, Sil"):
    """Yikici (geri alinamaz ya da riskli) bir islem oncesi standart
    "Evet/Vazgeç" onay popup'i.

    KOK NEDEN (kod incelemesinde bulundu - "6 adet neredeyse birebir kopya
    onay diyaloğu"): confirm_delete_day, confirm_discard_session,
    confirm_remove_exercise, confirm_delete_session, confirm_reset_all,
    confirm_import_backup fonksiyonlarinin HER BIRI ayni ~15 satirlik
    popup/buton iskeletini (content olustur, "Evet"/"Vazgeç" butonlari,
    fit_popup_to_content, popup.open) kendi icinde ayri ayri kopyalayip
    sadece baslik/mesaj/yapilacak-islemi degistiriyordu - bir davranis
    degisikligi (orn. buton rengi, animasyon ayari) gerektiginde 6 yerde
    ayri ayri yapilmak zorundaydi, biri unutulursa tutarsizlik olusurdu
    (nitekim "Vazgeç" butonlari animasyonsuz degildi, digerleri
    animasyonsuzdu - bkz. asagidaki animation=False notu).

    DUZELTME: ortak iskelet TEK bir yerde - on_confirm SADECE gercek islemi
    (state degisikligi + save + render) yapar, popup'i kapatmak bu
    fonksiyonun sorumlulugundadir.
    """
    content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(12), size_hint_y=None)
    content.bind(minimum_height=content.setter("height"))
    content.add_widget(label(message))
    row = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
    popup = Popup(title=title, content=content, size_hint=(0.85, None))
    fit_popup_to_content(popup, content)

    def do_confirm(*_a):
        # animation=False: dosyadaki diger popup dismiss/open cagrilariyla
        # tutarli olmasi icin (bkz. _build_exercise_picker/open_target_editor
        # icindeki KOK NEDEN notlari - kayma hatasinin asil sebebi buydu).
        popup.dismiss(animation=False)
        on_confirm()

    def do_cancel(*_a):
        popup.dismiss(animation=False)

    yes = styled_button(confirm_text, color=DANGER, text_color=(1, 1, 1, 1))
    no = styled_button("Vazgeç", color=RAISED, text_color=TEXT)
    yes.bind(on_release=do_confirm)
    no.bind(on_release=do_cancel)
    row.add_widget(no); row.add_widget(yes)
    content.add_widget(row)
    popup.open(animation=False)
    return popup


class Card(BoxLayout):
    """Tema karti: yumusak koseli yuzey + ince kenarlik."""
    def __init__(self, **kw):
        kw.setdefault("orientation", "vertical")
        super().__init__(**kw)
        bg_rect(self, CARD, radius=dp(18))
        with self.canvas.before:
            Color(*BORDER)
            self._border = Line(rounded_rectangle=(0, 0, 10, 10, dp(18)), width=1.0)
        self.bind(pos=self._upd_border, size=self._upd_border)
        self.padding = dp(14)
        self.spacing = dp(6)

    def _upd_border(self, *_):
        self._border.rounded_rectangle = (self.x + 0.5, self.y + 0.5, self.width - 1, self.height - 1, dp(18))


class WeeklyBarChart(BoxLayout):
    """UX incelemesinde bulunan bosluk icin eklendi: Rapor ekrani ONCEDEN
    sadece TEK haftanin (mevcut haftanin) sayilarini gosteriyordu - kullanici
    zaman icinde ilerleyip ilerlemedigini HICBIR sekilde goremiyordu. Bu,
    matplotlib gibi harici bir grafik kutuphanesine (Android derlemesine
    ekstra bir python-for-android recipe'i eklemek gerektirir, hem boyut
    hem kirilma riski) ihtiyac duymayan, sade bir dikey cubuk grafik -
    sadece Kivy'nin kendi BoxLayout/canvas'iyla (bg_rect) ciziliyor.

    points: [{"label": str, "value": float, "highlight": bool}, ...]
        - "highlight": genelde en son (mevcut) hafta icin True - o cubuk
          digerlerinden (MUTED yerine ACCENT ile) daha belirgin gorunur.
        - value 0 olan haftalar TAMAMEN gizlenmez (cubuk yoksa "bu hafta
          hic calismadim" bilgisi de kaybolurdu) - cok ince bir BORDER
          renginde "sifir cizgisi" olarak gosterilir.
    """
    def __init__(self, points, value_fmt=None, **kw):
        kw.setdefault("orientation", "horizontal")
        kw.setdefault("spacing", dp(6))
        kw.setdefault("size_hint_y", None)
        kw.setdefault("height", dp(130))
        super().__init__(**kw)
        max_val = max((p["value"] for p in points), default=0) or 1
        for p in points:
            val = p.get("value", 0)
            frac = max(0.0, min(1.0, val / max_val)) if max_val else 0.0
            cell = BoxLayout(orientation="vertical", spacing=dp(4))
            if val > 0:
                cell.add_widget(label(value_fmt(val) if value_fmt else f"{val:g}",
                                       size=11, color=MUTED, halign="center", height=dp(14)))
            else:
                cell.add_widget(BoxLayout(size_hint_y=None, height=dp(14)))
            bar_col = BoxLayout(orientation="vertical")
            bar_col.add_widget(BoxLayout(size_hint_y=(1 - frac) if val > 0 else 0.97))
            bar = BoxLayout(size_hint_y=frac if val > 0 else 0.03)
            bg_rect(bar, ACCENT if p.get("highlight") else (BORDER if val == 0 else FAINT), radius=dp(3))
            bar_col.add_widget(bar)
            cell.add_widget(bar_col)
            cell.add_widget(label(p.get("label", ""), size=11, color=MUTED, halign="center", height=dp(16)))
            self.add_widget(cell)


class LineIcon(Widget):
    """Cizgi simge (simge yazi tipi gerektirmeden, 24x24 kilavuzda cizilir)."""
    kind = StringProperty("home")
    color = ListProperty(list(MUTED))

    _PATHS = {
        "home": [[(3, 11), (12, 4), (21, 11)], [(5, 10), (5, 20), (10, 20), (10, 15), (14, 15), (14, 20), (19, 20), (19, 10)]],
        "dumbbell": [[(6, 4), (6, 20)], [(18, 4), (18, 20)], [(3, 8), (3, 16)], [(21, 8), (21, 16)], [(6, 12), (18, 12)]],
        "clock": [[(12, 8), (12, 12), (15, 14)]],
        "trend": [[(4, 18), (9, 12), (13, 15), (20, 6)], [(15, 6), (20, 6), (20, 11)]],
        "gear": [],
        "play": [],
        "check": [[(5, 12), (10, 17), (19, 7)]],
        "chevron": [[(9, 6), (15, 12), (9, 18)]],
        "plus": [[(12, 5), (12, 19)], [(5, 12), (19, 12)]],
        "timer": [[(12, 9), (12, 13), (14, 15)], [(9, 2), (15, 2)]],
        "arrow_up": [[(12, 19), (12, 5)], [(6, 11), (12, 5), (18, 11)]],
        "minus": [[(6, 12), (18, 12)]],
        "wave": [[(4, 14), (8, 10), (12, 14), (20, 6)]],
        "none": [],
    }
    _CIRCLES = {"clock": [(12, 12, 8)], "gear": [(12, 12, 3)], "timer": [(12, 13, 8)]}

    def __init__(self, **kw):
        super().__init__(**kw)
        self.bind(pos=self._draw, size=self._draw, kind=self._draw, color=self._draw)
        self._draw()

    def _draw(self, *_):
        self.canvas.clear()
        sc = min(self.width, self.height) / 24.0
        ox = self.center_x - 12 * sc
        oy = self.center_y - 12 * sc

        def pt(x, y):
            return (ox + x * sc, oy + (24 - y) * sc)

        w = max(1.0, 1.7 * sc)
        with self.canvas:
            Color(*self.color)
            for path in self._PATHS.get(self.kind, []):
                pts = []
                for x, y in path:
                    pts += list(pt(x, y))
                Line(points=pts, width=w, cap="round", joint="round")
            for cx, cy, r in self._CIRCLES.get(self.kind, []):
                px, py = pt(cx, cy)
                Line(circle=(px, py, r * sc), width=w)
            if self.kind == "gear":
                import math as _m
                for k in range(8):
                    a = k * _m.pi / 4
                    x1, y1 = pt(12 + 6 * _m.cos(a), 12 + 6 * _m.sin(a))
                    x2, y2 = pt(12 + 8.6 * _m.cos(a), 12 + 8.6 * _m.sin(a))
                    Line(points=[x1, y1, x2, y2], width=w, cap="round")
            if self.kind == "play":
                from kivy.graphics import Triangle
                a_, b_, c_ = pt(7, 5), pt(19, 12), pt(7, 19)
                Triangle(points=[*a_, *b_, *c_])


class Sparkline(Widget):
    """Kucuk cizgi grafik (Gelisim listesi). Duz seyreden seriler abartilmasin
    diye dikey olcek en az degerin %10'u kadar aralik kullanir."""
    color = ListProperty(list(ACCENT))

    def __init__(self, values, **kw):
        super().__init__(**kw)
        self.values = list(values)
        self.bind(pos=self._draw, size=self._draw, color=self._draw)
        self._draw()

    def _draw(self, *_):
        self.canvas.clear()
        v = self.values
        if len(v) < 2:
            return
        mx = max(v)
        rng = max(mx - min(v), abs(mx) * 0.10, 1e-6)
        base = mx - rng
        pts = []
        for i, val in enumerate(v):
            pts += [self.x + i * self.width / (len(v) - 1),
                    self.y + dp(2) + (val - base) / rng * (self.height - dp(4))]
        with self.canvas:
            Color(*self.color)
            Line(points=pts, width=dp(1.2), cap="round", joint="round")


class RButton(Button):
    """Yuvarlak koseli dugme (tema). outline=True: dolgusuz, ince kenarlikli
    (ikincil eylem). background_color yine dolgu rengini tutar."""
    radius = NumericProperty(dp(RADIUS))
    outline = BooleanProperty(False)
    border_color = ListProperty(list(BORDER))


def styled_button(text, color=ACCENT, text_color=ACCENT_TEXT, outline=None, **kw):
    """Tema dugmesi. Hiyerarsi: ACCENT dolgu = ana eylem; RAISED = ikincil
    (kenarlikli, dolgusuz); diger dolgular (SELECTED vb.) = secili durum.
    Metin normal yazimla (BUYUK HARF degil), Inter SemiBold."""
    kw.setdefault("font_name", "Roboto")
    kw.setdefault("bold", True)
    kw.setdefault("font_size", sp_(15))
    kw.setdefault("size_hint_y", None)
    kw.setdefault("height", dp(48))
    btn = RButton(text=text, background_normal="", background_down="", background_color=color,
                  color=text_color, **kw)
    btn.outline = (color == RAISED) if outline is None else outline
    return btn


def heading(text, size=24, color=TEXT, height=None):
    """Ekran/kart basligi (Oswald, sola dayali, tek satir, tasarsa kisaltilir)."""
    lbl = Label(text=text, font_name="Oswald", font_size=sp_(size), color=color,
                halign="left", valign="middle", shorten=True, shorten_from="right",
                size_hint_y=None, height=height if height is not None else dp(size + 10))
    lbl.bind(size=lambda *_: setattr(lbl, "text_size", lbl.size))
    return lbl


def chip(text, bg=None, fg=None, width=None, height=None):
    """Kucuk hap etiket (Sirada, Aktif, Deload...): varsayilan vurgu-yumusak zemin."""
    bg = ACCENT_SOFT if bg is None else bg
    fg = ACCENT if fg is None else fg
    c = Label(text=text, font_name="Roboto", font_size=sp_(12.5), bold=True, color=fg,
              size_hint=(None, None), size=(width or dp(len(text) * 8 + 24), height or dp(26)))
    bg_rect(c, bg, radius=dp(13))
    return c


def label(text, size=16, color=TEXT, bold=False, halign="left", **kw):
    # KOK NEDEN (silme onay popup'larinda ustteki satirlarin kaybolmasi /
    # "yazilar gozukmuyor" sikayeti): text_size, hem genislik HEM YUKSEKLIK
    # birlikte verildiginde Kivy metni O KUTUYA KIRPARAK ciziyor. Eski kod
    # `text_size = lb.size` yapiyordu - yani text_size'in yukseklik kismini
    # da etikettin O ANKI (henuz sarmadan once, varsayilan dp(20)) yuksekligine
    # esitliyordu. Bu da metni DAHA ILK KAREDE dp(20)'lik bir kutuya kirpiyor,
    # texture_size da (kirpilmis haliyle) hep ~dp(20) olarak geri donuyordu -
    # yani "gercek" (coklu satirli) yukseklik ASLA hesaplanamiyordu ve etiket
    # boyu hicbir zaman buyumuyordu: uzun/coklu-satir metinler (ornegin
    # "Antrenmanı Sil" onay yazisi) kalici olarak kirpilmis/eksik gorunuyordu.
    #
    # DUZELTME: text_size'in yukseklik kismini HIC vermiyoruz (None birakiyoruz)
    # - bu, Kivy'ye "metni bu genislige sar, yuksekligi metnin dogal ihtiyacina
    # gore SINIRSIZ hesapla" der. texture_size artik metnin GERCEK (kirpilmemis)
    # yuksekligini verir, o da asagidaki binding ile etiketin height'ina yaziliyor.
    lb = Label(text=text, font_size=sp_(size), color=color, bold=bold,
               halign=halign, valign="middle", size_hint_y=None, **kw)
    lb.bind(width=lambda *_: setattr(lb, "text_size", (lb.width, None)))
    lb.bind(texture_size=lambda *_: setattr(lb, "height", max(lb.texture_size[1], dp(20))))
    lb.text_size = (lb.width, None)
    return lb


# Task 21 (yazi tipi boyutu ayari) - kullanicinin Ayarlar'dan sectigi
# olcek burada TEK bir yerde tanimli; hem settings.py'deki secim
# butonlari hem de asagidaki sp_() bu sozlugu kullanir, boylece ikisi
# HICBIR ZAMAN birbirinden farkli/eskimis bir liste kullanamaz.
FONT_SCALE_CHOICES = (
    ("Küçük", 0.85),
    ("Normal", 1.0),
    ("Büyük", 1.2),
)


def font_scale():
    # KOK NEDEN/DESEN: weight_unit() ile AYNI desen - App.get_running_app()
    # her cagrida DOGRUDAN okunur, ayri bir modul-seviyesi degisken/cache
    # TUTULMAZ. Boylece kullanici Ayarlar'da yazi boyutunu degistirip
    # app.save() cagirdigi anda, bir SONRAKI ekran render'inda (screen'lerin
    # on_pre_enter'i zaten her girişte render() cagiriyor) sp_() OTOMATIK
    # olarak guncel degeri okur - ayri bir "tum ekranlari yeniden olustur"
    # mekanizmasina hic gerek kalmaz.
    try:
        app = App.get_running_app()
        return (app.state.get("settings") or {}).get("fontScale", 1.0)
    except Exception:
        return 1.0


def sp_(v):
    from kivy.metrics import sp
    return sp(v) * font_scale()


def open_number_pad(title, initial, on_ok, decimals=True, min_val=0, max_val=None):
    """Uygulama ici sayi tus takimi (sistem klavyesi ACILMAZ - bkz. make_stepper
    "sifir klavye" notu). Ilk tus mevcut degerin yerine gecer; en fazla 2 ondalik.
    Gecerli deger girilirse on_ok(float) cagrilir; aralik disiysa uyari verip acik kalir."""
    app = App.get_running_app()
    text = [("" if initial is None else (f"{initial:g}" if decimals else str(int(round(initial)))))]
    fresh = [True]
    content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10), size_hint_y=None)
    content.bind(minimum_height=content.setter("height"))
    display = mono_label("", size=28, color=TEXT, halign="center", bold=True, height=dp(56))
    bg_rect(display, BG, radius=dp(8))
    content.add_widget(display)

    def show():
        display.text = text[0] or "—"

    def press(key):
        t = text[0]
        if key == "back":
            text[0] = "" if fresh[0] else t[:-1]
            fresh[0] = False
        elif key == ".":
            if not decimals:
                return
            if fresh[0]:
                text[0] = "0."
            elif "." not in t:
                text[0] = (t or "0") + "."
            fresh[0] = False
        else:
            if fresh[0]:
                t = ""
                fresh[0] = False
            if len(t.replace(".", "")) >= 6:
                return
            if "." in t and len(t.split(".")[1]) >= 2:
                return
            text[0] = "" if (t == "0" and key == "0") else (key if t == "0" else t + key)
        show()

    grid = GridLayout(cols=3, spacing=dp(6), size_hint_y=None, height=dp(52) * 4 + dp(6) * 3)
    for key in ("7", "8", "9", "4", "5", "6", "1", "2", "3", ".", "0", "back"):
        b = styled_button("SİL" if key == "back" else key, color=RAISED, text_color=TEXT, height=dp(52))
        b.bind(on_release=lambda *_a, k=key: press(k))
        grid.add_widget(b)
    content.add_widget(grid)

    btn_row = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
    cancel = styled_button("İptal", color=RAISED, text_color=TEXT, height=dp(48))
    ok = styled_button("Tamam", color=ACCENT, text_color=ACCENT_TEXT, height=dp(48))
    btn_row.add_widget(cancel)
    btn_row.add_widget(ok)
    content.add_widget(btn_row)
    popup = Popup(title=title, content=content, size_hint=(0.88, None))
    fit_popup_to_content(popup, content)

    def do_ok(*_):
        t = text[0].rstrip(".")
        if not t:
            toast(app, "Bir değer gir")
            return
        v = float(t)
        if (min_val is not None and v < min_val) or (max_val is not None and v > max_val):
            toast(app, f"Değer {min_val:g} ile {max_val:g} arasında olmalı" if max_val is not None
                  else f"Değer en az {min_val:g} olmalı")
            return
        popup.dismiss(animation=False)
        on_ok(v)

    cancel.bind(on_release=lambda *_: popup.dismiss(animation=False))
    ok.bind(on_release=do_ok)
    show()
    popup.open(animation=False)
    popup.number_pad_press = press      # testler icin: tus basimini dogrudan simule eder
    return popup


def make_stepper(hint, val, step=1, decimals=False, min_val=0, max_val=None,
                  btn_width=None, row_height=None, manual=False, on_change=None):
    """Uygulamadaki HER sayisal deger girisi icin ortak, klavye ACMAYAN
    bileşen. Android'de bazi cihazlarda (dogrulandi: Samsung + Gboard)
    herhangi bir TextInput'a dokunulup klavye acilinca uygulama tamamen
    donuyordu - input_type, softinput modu, manifest ayari gibi butun
    Python/Kivy taraflı duzeltmeler denendi ve HICBIRI degistirmedi; yani
    sorun native/Android tarafinda gercek bir kilitlenmeydi. Kok nedeni
    bulmak yerine EN BASIT ve KESIN cozum uygulandi: uygulamada artik hicbir
    yerde TextInput/klavye kullanilmiyor. Butun sayisal degerler (set,
    tekrar, agirlik, RIR, dinlenme...) bu +/- sayaciyla giriliyor - kisa
    dokunus bir adim, basili tutmak (0.4sn sonra) hizla tekrar eden
    adimlarla degeri degistiriyor.

    manual=True: degerin ustune dokununca uygulama ici sayi tus takimi acilir
    (sistem klavyesi degil) - buyuk atlamalarda +/- yerine dogrudan deger girilir.

    Donen widget'in ".value" ozelligi her zaman guncel (float ya da None)
    degeri tutar.
    """
    row_h = row_height if row_height is not None else dp(52)
    btn_w = btn_width if btn_width is not None else dp(38)
    btn_w = min(btn_w, row_h - dp(10))

    box = BoxLayout(orientation="vertical", size_hint_y=None,
                     height=row_h + dp(20), spacing=dp(4))
    box.value = float(val) if val not in (None, "") else None

    box.add_widget(label(hint, size=12, color=MUTED, height=dp(16)))

    # Tek yuvarlak kutu icinde: (−) [deger tam ortada] (+)
    row = BoxLayout(size_hint_y=None, height=row_h, spacing=dp(4),
                    padding=(dp(5), (row_h - btn_w) / 2.0))
    bg_rect(row, BG, radius=dp(RADIUS))
    with row.canvas.before:
        Color(*BORDER)
        _outline = Line(rounded_rectangle=(0, 0, 10, 10, dp(RADIUS)), width=1.1)
    row.bind(pos=lambda w, *_: setattr(_outline, "rounded_rectangle", (w.x, w.y, w.width, w.height, dp(RADIUS))),
             size=lambda w, *_: setattr(_outline, "rounded_rectangle", (w.x, w.y, w.width, w.height, dp(RADIUS))))
    minus = styled_button("−", color=RAISED, text_color=TEXT, outline=False, font_size=sp_(19),
                           size_hint_x=None, width=btn_w, height=btn_w)
    minus.radius = btn_w / 2.0
    val_lbl = mono_label("—", size=18, color=TEXT, bold=True, halign="center", height=btn_w)
    plus = styled_button("+", color=RAISED, text_color=TEXT, outline=False, font_size=sp_(19),
                          size_hint_x=None, width=btn_w, height=btn_w)
    plus.radius = btn_w / 2.0

    def refresh():
        if box.value is None:
            val_lbl.text = "—"
        else:
            val_lbl.text = f"{box.value:g}" if decimals else str(int(round(box.value)))

    def apply_delta(delta):
        base = box.value if box.value is not None else 0
        new = round(base + delta, 2)
        if min_val is not None:
            new = max(min_val, new)
        if max_val is not None:
            new = min(max_val, new)
        box.value = new
        refresh()
        if on_change is not None:
            on_change(box.value)

    def make_hold(delta, btn):
        # KOK NEDEN 1 (video ile bildirilen "takildi" hatasi): Android'de bazi
        # dokunuslar on_press'i arada on_release olmadan iki kez tetikleyebiliyor;
        # eskiden her start() ev[0]'in ustune yaziyor, ilk interval iptal
        # edilemez hale gelip sonsuza kadar calisiyordu. start() artik
        # idempotent (zaten calisan interval varsa no-op).
        # KOK NEDEN 2 (detayli incelemede bulundu): Kivy ButtonBehavior,
        # parmak dugmenin DISINDA kaldirilirsa on_release'i HIC tetiklemiyor
        # (sadece butonun gorunur durumunu sifirliyor). Yani basili tutup
        # parmagi kaydirarak birakinca stop() hic cagrilmiyor, deger durmadan
        # artiyordu. DUZELTME: her tick'te dugme hala basili mi (state=="down")
        # diye bakiliyor; degilse interval iptal ediliyor. Ek emniyet olarak bir
        # basili tutma en fazla ~18 sn (150 tick) surebilir.
        ev = [None]
        ticks = [0]

        def stop(*_):
            if ev[0] is not None:
                ev[0].cancel()
                ev[0] = None

        def _tick(*_):
            ticks[0] += 1
            if btn.state != "down" or ticks[0] > 150:
                stop()
                return
            apply_delta(delta)

        def start(*_):
            if ev[0] is not None:
                return
            ticks[0] = 0
            apply_delta(delta)
            ev[0] = Clock.schedule_interval(_tick, 0.12)

        return start, stop

    m_start, m_stop = make_hold(-step, minus)
    p_start, p_stop = make_hold(step, plus)
    minus.bind(on_press=m_start, on_release=m_stop)
    plus.bind(on_press=p_start, on_release=p_stop)

    refresh()
    row.add_widget(minus)
    if manual:
        # Deger alani "girdi kutusu" gibi (koyu zemin) gorunur ve dokunulabilir.
        tap = ClickableRow()
        bg_rect(tap, BG, radius=dp(8))
        tap.add_widget(val_lbl)

        def open_pad(*_):
            def got(v):
                box.value = float(v)
                refresh()
                if on_change is not None:
                    on_change(box.value)
            open_number_pad(hint, box.value, got, decimals=decimals, min_val=min_val, max_val=max_val)

        tap.bind(on_release=open_pad)
        box.value_tap = tap
        row.add_widget(tap)
    else:
        row.add_widget(val_lbl)
    row.add_widget(plus)
    box.add_widget(row)

    def set_value(v):
        """Degeri koddan ayarlar (ornegin 'Varsayilan' dugmesi)."""
        box.value = float(v) if v is not None else None
        refresh()

    box.set_value = set_value
    return box


def mono_label(text, size=14, color=MUTED, halign="left", **kw):
    width = kw.pop("width", None)
    if width is not None:
        kw["size_hint_x"] = None
        kw["width"] = width
    kw.setdefault("bold", True)
    lb = Label(text=text, font_size=sp_(size), color=color,
               halign=halign, valign="middle", size_hint_y=None, **kw)
    lb.bind(size=lambda *_: setattr(lb, "text_size", lb.size))
    if "height" not in kw:
        lb.height = dp(20)
    # Boyutu bastan sabit verilen etiketlerde (genislik+yukseklik) size hic
    # degismeyebilir; hizalama (halign) icin text_size'i hemen ayarla.
    lb.text_size = lb.size
    return lb


class ClickableRow(ButtonBehavior, BoxLayout):
    pass


def exercise_search_input(hint="Hareket ara…"):
    """Hareket adiyla arama/filtreleme icin TEK, paylasilan TextInput
    fabrikasi.

    KOK NEDEN (UX incelemesi - kullanicidan gelen istek, "Hareketler
    ekraninda arama yok"): uygulamada BILINCLI olarak sadece TEK bir
    yerde (hareket secici popup'i, screens/program.py) klavye/TextInput
    kullanilmasina izin verilmisti - digger her yerde (Set/Tekrar/Agirlik/
    RIR/Dinlenme...) hala +/- stepper var (bkz. make_stepper() notundaki
    "sifir klavye" kurali). Hareketler ekranina da bir arama kutusu
    eklemek YENI bir keyfi klavye yuzeyi acmak degil - AYNI amaca (hareket
    adiyla arama) hizmet eden, GORUNUMU/DAVRANISI BIREBIR AYNI olan TEK
    bir bilesenin ikinci bir baglamda TEKRAR KULLANILMASI, o yuzden bu
    fabrika fonksiyonu her iki yerde de (picker + Hareketler ekrani)
    cagrilir - iki ayri ozel-durum TextInput yerine TEK, ortak bir tanim.
    """
    return TextInput(
        hint_text=hint, multiline=False,
        size_hint_y=None, height=dp(44),
        background_color=RAISED, foreground_color=TEXT, hint_text_color=MUTED,
        cursor_color=ACCENT, padding=[dp(10), dp(11), dp(10), dp(10)],
        font_name="Oswald", font_size=sp_(14),
    )


def note_input(text=""):
    """Bir hareket icin serbest metin NOT alani (kullanicidan gelen istek -
    "bazı hareketlere not eklemek istiyorum").

    KOK NEDEN (neden yine bir TextInput - "sifir klavye" kuralina istisna):
    make_stepper()'daki "sifir klavye" kurali, SAYISAL degerler (set/tekrar/
    agirlik/RIR/dinlenme) icindi - bunlarin hepsi +/- ile ifade edilebilir.
    Bir NOT ("dirsekleri içeride tut", "sağ omuz dikkat" gibi) dogasi geregi
    serbest metin - bir sayaçla girilemez. exercise_search_input() (hareket
    ARAMA kutusu) uygulamadaki BILINCLI TEK klavye istisnasiydi; bu, aynı
    gerekcelerle (kullanicidan gelen acik istek, sayisal bir alternatifi
    olmayan bir ihtiyac) eklenen IKINCI ve YINE BILINCLI istisna - "sifir
    klavye" kurali "gereksiz yere klavye acma" anlamina geliyor, "hicbir
    zaman serbest metin gerektirmeyen bir ozellik eklenmez" anlamina
    gelmiyor.

    multiline=True: notlar birden fazla satira sigacak kadar uzun olabilir
    (ör. "1. ısınma setinde hafif başla, 2. sette tam ağırlık"). Yukseklik
    sabit degil - Hedef popup'inin geri kalani gibi (bkz. fit_popup_to_content)
    icerige gore genisleyebilsin diye size_hint_y=None + minimum_height
    disaridan (open_target_editor icinde) baglaniyor.
    """
    ti = TextInput(
        text=text, hint_text="Not (opsiyonel) — ör. \"dirsekleri içeride tut\"",
        multiline=True, size_hint_y=None, height=dp(72),
        background_color=RAISED, foreground_color=TEXT, hint_text_color=MUTED,
        cursor_color=ACCENT, padding=[dp(10), dp(10), dp(10), dp(10)],
        font_name="Oswald", font_size=sp_(13),
    )
    return ti


class _PickerRow(RecycleDataViewBehavior, Button):
    """Hareket secici (screens/program.py: _build_exercise_picker, Task 17)
    icin RecycleView satir gorunumu.

    KOK NEDEN / DUZELTME (bkz. _build_exercise_picker basindaki KOK NEDEN
    notu): eski kod, arama/filtre her degistiginde eslesen HER hareket icin
    (217'ye kadar) ayri bir Button nesnesi olusturuyordu. RecycleView bunun
    yerine bu sinifin SINIRLI sayida (yalnizca o an EKRANDA GORUNEN + kucuk
    bir tampon kadar) ornegini olusturup kaydirma sirasinda AYNI ornaklari
    YENIDEN KULLANIR (sadece .text ve tiklama geri cagirimini degistirir) -
    217 satirin tamami icin degil, gorunen ~10-15 satir icin widget kurulur.

    Gorunum/stil (RAISED zemin, TEXT renk, dp(38) yukseklik, Button'in
    varsayilan fontu) RecycleView-ONCESI koddaki satir Button'i ile BIREBIR
    AYNI - degisen sadece somutlastirma stratejisi, davranis/gorunum degil.
    """

    def __init__(self, **kw):
        super().__init__(**kw)
        self.background_normal = ""
        self.background_down = ""
        self.background_color = RAISED
        self.color = TEXT
        self.size_hint_y = None
        self.height = dp(38)
        self._pick_cb = None

    def refresh_view_attrs(self, rv, index, data):
        # NOT: data'daki 'on_release' anahtarini KASITLI olarak super()'a
        # AKTARMIYORUZ - o gercek bir Kivy ozelligi degil (Button'da bir
        # EVENT), RecycleDataViewBehavior'un varsayilan otomatik-setattr
        # mekanizmasina verilirse hataya yol acar. Callback'i kendimiz
        # saklayip asagidaki on_release()'te elle cagiriyoruz.
        self._pick_cb = data.get("on_release")
        self.text = data.get("text", "")
        return super().refresh_view_attrs(rv, index, {})

    def on_release(self):
        if self._pick_cb is not None:
            self._pick_cb()


HIST_PAD = dp(12)
HIST_HEAD_H = dp(40)
HIST_SUMMARY_H = dp(18)
HIST_SPACING = dp(6)
HIST_EX_NAME_H = dp(22)
HIST_SET_ROW_H = dp(24)
HIST_SET_COLS = 3
HIST_SUB_H = dp(18)
HIST_EX_PAD = dp(8)


def _has_target(ex):
    return bool(ex.get("targetSets") or ex.get("targetRepsMin")
                or ex.get("targetRepsMax") or ex.get("targetWeight"))


def _hist_exercise_height(ex):
    n = len(ex["sets"])
    rows = max(1, -(-n // HIST_SET_COLS))
    return (HIST_EX_PAD + HIST_EX_NAME_H + rows * HIST_SET_ROW_H
            + (HIST_SUB_H if _has_target(ex) else 0))


def history_card_height(exercises, expanded=False):
    """_HistorySessionRow yuksekligi, satir KURULMADAN once (RecycleView her
    satirin yuksekligini onceden bilmek zorunda). Asagidaki sabitler
    _HistorySessionRow'un gercekte kurdugu olculerle BIREBIR ayni.
    Kapali kart: baslik + ozet satiri. Acik kart: + her hareket (ad satiri,
    3'erli set izgarasi, hedefliyse karsilastirma satiri)."""
    total = HIST_PAD * 2 + HIST_HEAD_H + HIST_SPACING + HIST_SUMMARY_H
    if expanded:
        for ex in exercises:
            total += HIST_SPACING + _hist_exercise_height(ex)
    return total


class _HistorySessionRow(RecycleDataViewBehavior, BoxLayout):
    """Gecmis ekrani (screens/history.py) icin RecycleView satir gorunumu:
    sadece ekranda gorunen kadar satir widget'i kurulur, kaydirmada yeniden
    kullanilir. Kapaliyken ozet (tarih, gun, tonaj, hareket/set sayisi);
    basliga dokununca hareketler ve setler acilir. Setler 3'erli izgarada
    gosterilir (uzun/ondalikli set listeleri artik tasmaz)."""

    def __init__(self, **kw):
        super().__init__(**kw)
        self.orientation = "vertical"
        self.padding = HIST_PAD
        self.spacing = HIST_SPACING
        bg_rect(self, CARD)
        self._on_delete_cb = None
        self._on_toggle_cb = None

    def refresh_view_attrs(self, rv, index, data):
        self.clear_widgets()
        self._on_delete_cb = data.get("on_delete")
        self._on_toggle_cb = data.get("on_toggle")
        self._build_content(data["session"], bool(data.get("expanded")))
        return super().refresh_view_attrs(rv, index, {})

    def _build_content(self, s, expanded):
        from datetime import datetime
        dt = datetime.fromtimestamp(s["startedAt"] / 1000)
        tonnage = core.session_tonnage(s)
        head = ClickableRow(size_hint_y=None, height=HIST_HEAD_H, spacing=dp(8))
        title_col = BoxLayout(orientation="vertical")
        title_col.add_widget(mono_label(dt.strftime("%d.%m.%Y"), size=15, color=TEXT, height=dp(20)))
        title_col.add_widget(mono_label(s.get("dayName") or "Serbest antrenman", size=13, color=MUTED,
                                        bold=False, height=dp(20)))
        head.add_widget(title_col)
        head.add_widget(mono_label(fmt_weight(tonnage), size=15, color=TEXT, bold=True, halign="right",
                                   height=HIST_HEAD_H))
        del_btn = Button(text="×", size_hint=(None, None), size=(ICON_BTN_SIZE, ICON_BTN_SIZE),
                         background_color=TRANSPARENT, color=MUTED, font_size=sp_(18))
        del_btn.bind(on_release=lambda *_: self._on_delete_cb() if self._on_delete_cb else None)
        head.add_widget(del_btn)
        head.bind(on_release=lambda *_: self._on_toggle_cb() if self._on_toggle_cb else None)
        self.head_row = head
        self.add_widget(head)

        n_ex = sum(1 for e in s["exercises"] if any(not st.get("isWarmup") for st in e["sets"]))
        n_sets = sum(1 for e in s["exercises"] for st in e["sets"] if not st.get("isWarmup"))
        feel = {"easy": "kolay", "ok": "tam yerinde", "hard": "çok zor"}.get(s.get("feel"))
        summary = f"{n_ex} hareket · {n_sets} set" + (f" · {feel}" if feel else "")
        summary += "  ·  gizle" if expanded else "  ·  ayrıntı için dokun"
        if s.get("isDeload"):
            summary = "deload · " + summary
        self.add_widget(mono_label(summary, size=12.5, color=FAINT, bold=False, height=HIST_SUMMARY_H))
        if not expanded:
            return

        # Once set girilmis hareketler, sonra bos olanlar
        exercises = sorted(s["exercises"], key=lambda e: 0 if any(not st.get("isWarmup") for st in e["sets"]) else 1)
        for ex in exercises:
            cmp = core.history_exercise_compare(ex)
            is_empty = cmp["delta"][0] == "none"
            block = BoxLayout(orientation="vertical", size_hint_y=None,
                              height=_hist_exercise_height(ex), padding=(0, HIST_EX_PAD, 0, 0))
            block.add_widget(mono_label(ex["name"], size=14, color=FAINT if is_empty else TEXT,
                                        height=HIST_EX_NAME_H))
            grid = GridLayout(cols=HIST_SET_COLS, size_hint_y=None, row_force_default=True,
                              row_default_height=HIST_SET_ROW_H,
                              height=max(1, -(-len(ex["sets"]) // HIST_SET_COLS)) * HIST_SET_ROW_H)
            if not ex["sets"]:
                grid.add_widget(mono_label("set girilmedi", size=13, color=FAINT, bold=False,
                                           height=HIST_SET_ROW_H))
            for st in ex["sets"]:
                txt = f"{to_display_weight(st['weight']):g} × {st['reps']}"
                if st.get("isWarmup"):
                    txt = "ısı " + txt
                grid.add_widget(mono_label(txt, size=13.5, color=FAINT if st.get("isWarmup") else TEXT,
                                           bold=False, height=HIST_SET_ROW_H))
            block.add_widget(grid)
            if _has_target(ex):
                dtxt = cmp["delta"][1] or ""
                if cmp.get("weightDiffKg") is not None and not dtxt:
                    d = to_display_weight(cmp["weightDiffKg"])
                    dtxt = f"{'+' if d > 0 else ''}{d:g} {weight_unit()}"
                color = {"up": ACCENT, "down": DANGER, "eq": STEEL, "none": FAINT}.get(cmp["delta"][0], FAINT)
                sets_badge = cmp.get("setsBadge")
                if sets_badge and sets_badge[2] == "under":
                    inc = f"{sets_badge[0]}/{sets_badge[1]} set"
                    dtxt = f"{inc} · {dtxt}" if dtxt else inc
                    color = DANGER
                sub = BoxLayout(size_hint_y=None, height=HIST_SUB_H, spacing=dp(6))
                sub.add_widget(mono_label("hedef " + target_label(ex), size=12.5, color=FAINT, bold=False,
                                          height=HIST_SUB_H))
                if dtxt:
                    sub.add_widget(mono_label(dtxt, size=12.5, color=color, halign="right", height=HIST_SUB_H))
                block.add_widget(sub)
            self.add_widget(block)


_DAY_NAME_RE = re.compile(r'^\s*(\d+)\s*\.\s*G[üu]n\s*:\s*(.+?)\s*(?:\(([^)]*)\))?\s*$', re.IGNORECASE)
def parse_day_name(name):
    """'1. Gün: İtiş (Göğüs-Omuz-Triceps)' -> ('01', 'İtiş', 'Göğüs-Omuz-Triceps').
    Bu kaliba uymayan (kullanicinin kendi yeniden adlandirdigi) isimler icin
    ordinal/meta bos doner, headline oldugu gibi kullanilir.
    Sondaki " (Kopya)" isaretleri (gunu cogaltinca eklenir) once ayrilir, yoksa
    "(Göğüs) (Kopya)" icin kas grubu bilgisi kaybolurdu; isaret basliga eklenir."""
    mc = re.search(r'((?:\s*\(Kopya\))+)\s*$', name)
    copies = mc.group(1).strip() if mc else ""
    base = name[:mc.start()] if mc else name
    m = _DAY_NAME_RE.match(base)
    if m:
        ordinal = m.group(1).zfill(2)
        headline = m.group(2).strip()
        meta = m.group(3).strip() if m.group(3) else None
        return ordinal, (headline + " " + copies).strip(), meta
    return None, name, None


def tr_upper(s):
    """Python'un str.upper()'ı Turkce'ye ozgu degil: 'i' -> 'I' (noktasiz) yapar,
    oysa Turkce'de 'i' harfinin buyugu noktali 'İ'dir. Once bu iki harfi elle
    cevirip sonra genel upper() uyguluyoruz."""
    return s.replace("i", "İ").replace("ı", "I").upper()


def toast(app, msg):
    app.root_widget.show_toast(msg)


def _step_display_params():
    """Artis adimi sayaci icin gosterim birimindeki (min, max, adim)."""
    if weight_unit() == "lb":
        return 0.5, 110.0, 0.5
    return core.MIN_INCREMENT_STEP_KG, core.MAX_INCREMENT_STEP_KG, 0.25


class IncrementChooser(BoxLayout):
    """Hareket icin artis adimini SERBEST (+/- sayaci) sectiren bilesen.

    .value -> secili adim (kg) ya da None (= genel varsayilan adim kullan).
    Depoya yazilacak kg degeri, kullanici sayaci degistirmediyse BIREBIR
    korunur (lb yuvarlamasi kayitli degeri sessizce oynatmasin)."""

    def __init__(self, state, name, **kw):
        super().__init__(orientation="vertical", size_hint_y=None, spacing=dp(4), **kw)
        mn, mx, step = _step_display_params()
        self._custom = core.custom_increment_step(name, state)
        default_kg = core.default_increment_kg(state)
        self._default_disp = round_display_weight(to_display_weight(default_kg))
        start_kg = self._custom if self._custom is not None else default_kg
        self._initial = round_display_weight(to_display_weight(start_kg))
        self._stepper = make_stepper(
            f"Artış adımı (makineye göre) · {weight_unit()}", self._initial,
            step=step, decimals=True, min_val=mn, max_val=mx)
        self._reset = False
        reset = styled_button(f"Varsayılan ({self._default_disp:g})", color=RAISED, text_color=TEXT,
                              height=dp(34), font_size=sp_(12))
        reset.bind(on_release=self._on_reset)
        self.add_widget(self._stepper)
        self.add_widget(reset)
        self.height = self._stepper.height + dp(34) + dp(4)

    def _on_reset(self, *_):
        self._stepper.set_value(self._default_disp)
        self._reset = True

    @property
    def value(self):
        cur = self._stepper.value
        if cur is None:
            return None
        if self._reset and cur == self._default_disp:
            return None
        if cur == self._initial:
            return self._custom          # degismedi: eski kesin deger (ya da None)
        return to_storage_kg(cur)


def make_increment_chooser(state, name):
    return IncrementChooser(state, name)


def fmt_clock(seconds):
    """Saniyeyi 'd:ss' (ornek 90 -> '1:30') bicimine cevirir; negatif -> 0:00."""
    seconds = max(0, int(seconds))
    return f"{seconds // 60}:{seconds % 60:02d}"


def vibrate(ms=400):
    """Android'de kisa titresim (dinlenme bitti uyarisi). Masaustunde / izin
    ya da API yoksa SESSIZCE hicbir sey yapmaz - uyari ek bir ozellik, asla
    hata kaynagi olmamali."""
    try:
        from jnius import autoclass
        activity = autoclass("org.kivy.android.PythonActivity").mActivity
        ctx = autoclass("android.content.Context")
        activity.getSystemService(ctx.VIBRATOR_SERVICE).vibrate(int(ms))
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Yardimci: hedef metni
# ---------------------------------------------------------------------------
def target_label(ex):
    parts = []
    rmin, rmax = ex.get("targetRepsMin"), ex.get("targetRepsMax")
    reps = f"{rmin}-{rmax}" if rmin and rmax and rmin != rmax else (rmin or rmax)
    sets = ex.get("targetSets")
    if sets and reps:
        parts.append(f"{sets}×{reps}")
    elif sets:
        parts.append(f"{sets} set")
    elif reps:
        parts.append(f"{reps} tekrar")
    if ex.get("targetWeight"):
        parts.append(fmt_weight(ex["targetWeight"]))
    return " · ".join(parts)


def _find_scrollview(widget):
    if isinstance(widget, ScrollView):
        return widget
    for c in widget.children:
        found = _find_scrollview(c)
        if found is not None:
            return found
    return None
