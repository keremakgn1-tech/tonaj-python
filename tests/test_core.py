import copy
"""
Tonaj - core.py icin otomatik test paketi.

KOK NEDEN (kod incelemesinde bulundu - "hic otomatik test yok"): core.py
bilerek Kivy'den bagimsiz tasarlanmis (dosyanin kendi docstring'i de bunu
soyluyor) ama bu potansiyel hic kullanilmiyordu - main.py'nin UI degisiklikleri
sirasinda is mantiginin sessizce bozulup bozulmadigini anlamanin hicbir hizli
yolu yoktu. Bu dosya, kod incelemesinde "regresyon riski en yuksek" olarak
isaretlenen ucaklari (kayit/okuma, onerilen agirlik/PR mantigi, gecmis
karsilastirma dallanmalari) ve genel CRUD islemlerini kapsar.

Calistirmak icin: python3 -m pytest tests/ -v  (repo kokunden)
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import core


# ---------------------------------------------------------------------------
# Yardimcilar
# ---------------------------------------------------------------------------
def make_set(weight, reps, is_warmup=False, rir=None):
    s = {"weight": weight, "reps": reps}
    if is_warmup:
        s["isWarmup"] = True
    if rir is not None:
        s["rir"] = rir
    return s


# Testlerdeki kucuk zaman damgalari (1000, 2000...) siralamayi korur ama GERCEK
# tarihe cevrilir: aksi halde 1970 tarihli kayitlar "ara verme" (14+ gun) kuralini
# tetikler. Taban: 3 gun once; her birim 1 sn.
RECENT_BASE_MS = core.now_ms() - 3 * 86400000


def ts(x):
    return RECENT_BASE_MS + int(x) * 1000 if x < 10 ** 11 else x


def make_history_session(name, sets, started_at=1000, day_id=None, is_deload=False,
                          session_id="s1", target=None):
    started_at = ts(started_at)
    ex = {"name": name, "sets": sets}
    if target:
        ex.update(target)
    return {
        "id": session_id, "startedAt": started_at, "dayId": day_id,
        "dayName": None, "isDeload": is_deload, "exercises": [ex], "note": "",
    }


# ---------------------------------------------------------------------------
# default_state / save_state / load_state
# ---------------------------------------------------------------------------
def test_default_state_shape():
    s = core.default_state()
    assert s["activeSession"] is None
    assert s["history"] == []
    assert s["program"] == {"days": [], "goal": "hypertrophy"}
    assert s["library"] == []
    assert s["settings"]["fontScale"] == 1.0


def test_save_and_load_round_trip(tmp_path):
    path = str(tmp_path / "tonaj_state.json")
    state = core.default_state()
    state["library"].append("Özel Hareket")
    core.save_state(path, state)

    loaded, is_new, recovered = core.load_state(path)
    assert is_new is False
    assert recovered is False
    assert loaded["library"] == ["Özel Hareket"]


def test_load_state_creates_default_when_missing(tmp_path):
    path = str(tmp_path / "does_not_exist.json")
    state, is_new, recovered = core.load_state(path)
    assert is_new is True
    assert recovered is False
    assert state["program"]["days"] == []
    assert os.path.exists(path)  # ilk acilista dosya olusturulmus olmali


def test_load_state_recovers_from_corrupt_json(tmp_path):
    # KOK NEDEN regresyon testi: bozuk JSON'un uygulamayi KALICI olarak
    # cokertmemesi gerekiyor - bkz. core.load_state icindeki not.
    path = str(tmp_path / "tonaj_state.json")
    with open(path, "w", encoding="utf-8") as f:
        f.write("{bu gecerli bir json degil!!!")

    state, is_new, recovered = core.load_state(path)
    assert recovered is True
    assert is_new is True
    assert state["program"]["days"] == []
    # bozuk dosya SILINMEMIS, yeniden adlandirilmis olmali
    corrupt_files = [f for f in os.listdir(tmp_path) if ".corrupt-" in f]
    assert len(corrupt_files) == 1
    # ve yeni, gecerli bir dosya yerine yazilmis olmali
    assert os.path.exists(path)
    with open(path) as f:
        import json
        json.load(f)  # patlamamali


def test_load_state_recovers_when_json_is_not_a_dict(tmp_path):
    path = str(tmp_path / "tonaj_state.json")
    with open(path, "w", encoding="utf-8") as f:
        f.write("[1, 2, 3]")  # gecerli JSON ama dict degil

    state, is_new, recovered = core.load_state(path)
    assert recovered is True
    assert state["history"] == []


def test_load_state_repairs_minor_inner_problems_without_losing_data(tmp_path):
    # ic yapida kucuk hata (sets liste degil): eskiden TUM dosya kenara alinip
    # veri kayboluyordu; artik onarilir ve gecmis korunur.
    path = str(tmp_path / "tonaj_state.json")
    import json
    bad = core.default_state()
    bad["history"] = [{"id": "x", "startedAt": 1, "exercises": [
        {"name": "Bench Press", "sets": "bu bir liste olmali ama string"}
    ]}]
    with open(path, "w", encoding="utf-8") as f:
        json.dump(bad, f)

    state, is_new, recovered = core.load_state(path)
    assert recovered is False
    assert len(state["history"]) == 1
    assert state["history"][0]["exercises"][0]["sets"] == []


def test_load_state_recovers_when_structure_is_invalid(tmp_path):
    path = str(tmp_path / "tonaj_state.json")
    import json
    bad = core.default_state()
    bad["history"] = "liste degil"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(bad, f)
    state, is_new, recovered = core.load_state(path)
    assert recovered is True
    assert state["history"] == []


# ---------------------------------------------------------------------------
# validate_state_schema
# ---------------------------------------------------------------------------
def test_validate_state_schema_accepts_default_state():
    core.validate_state_schema(core.default_state())  # patlamamali


def test_validate_state_schema_rejects_non_dict():
    with pytest.raises(ValueError):
        core.validate_state_schema([1, 2, 3])


def test_validate_state_schema_rejects_missing_keys():
    with pytest.raises(ValueError, match="eksik alan"):
        core.validate_state_schema({"history": []})


def test_validate_state_schema_rejects_non_list_history():
    data = core.default_state()
    data["history"] = "olmamali"
    with pytest.raises(ValueError):
        core.validate_state_schema(data)


def test_validate_state_schema_rejects_bad_set_weight_type():
    data = core.default_state()
    data["history"] = [make_history_session("Bench Press", [
        {"weight": "cok-agir", "reps": 5}
    ])]
    with pytest.raises(ValueError, match="sayısal"):
        core.validate_state_schema(data)


def test_validate_state_schema_accepts_valid_history():
    data = core.default_state()
    data["history"] = [make_history_session("Bench Press", [make_set(100, 5)])]
    core.validate_state_schema(data)  # patlamamali


# ---------------------------------------------------------------------------
# validate_state_schema - settings.fontScale (Task 21)
# ---------------------------------------------------------------------------
def test_validate_state_schema_rejects_non_numeric_font_scale():
    data = core.default_state()
    data["settings"]["fontScale"] = "buyuk"
    with pytest.raises(ValueError, match="fontScale"):
        core.validate_state_schema(data)


def test_validate_state_schema_rejects_bool_font_scale():
    # bool, Python'da int'in alt sinifi (isinstance(True, int) == True) -
    # yanlislikla kabul edilmesin diye ayri bir test.
    data = core.default_state()
    data["settings"]["fontScale"] = True
    with pytest.raises(ValueError, match="fontScale"):
        core.validate_state_schema(data)


def test_validate_state_schema_rejects_out_of_range_font_scale():
    data = core.default_state()
    data["settings"]["fontScale"] = 5.0
    with pytest.raises(ValueError, match="fontScale"):
        core.validate_state_schema(data)


def test_validate_state_schema_accepts_missing_settings():
    # Eski yedeklerde "settings" hic olmayabilir - zorunlu degil.
    data = core.default_state()
    del data["settings"]
    core.validate_state_schema(data)  # patlamamali


def test_validate_state_schema_accepts_valid_font_scale_choices():
    for _name, val in (("Küçük", 0.85), ("Normal", 1.0), ("Büyük", 1.2)):
        data = core.default_state()
        data["settings"]["fontScale"] = val
        core.validate_state_schema(data)  # patlamamali


# ---------------------------------------------------------------------------
# Antrenman oturumu: start/add_set/finish/discard + tonaj
# ---------------------------------------------------------------------------
def test_session_tonnage_ignores_warmup_sets():
    session = {"exercises": [{"name": "Squat", "sets": [
        make_set(60, 10, is_warmup=True),   # ısınma, sayılmamalı
        make_set(100, 5),
        make_set(100, 5),
    ]}]}
    assert core.session_tonnage(session) == 1000.0  # sadece 2x(100*5)


def test_add_set_detects_pr():
    state = core.default_state()
    state["history"] = [make_history_session("Deadlift", [make_set(140, 3)])]
    core.start_session(state)
    core.add_exercise_to_session(state, "Deadlift")
    is_pr = core.add_set(state, 0, weight=150, reps=3)
    assert is_pr is True


def test_add_set_below_previous_max_is_not_pr():
    state = core.default_state()
    state["history"] = [make_history_session("Deadlift", [make_set(140, 3)])]
    core.start_session(state)
    core.add_exercise_to_session(state, "Deadlift")
    is_pr = core.add_set(state, 0, weight=130, reps=3)
    assert is_pr is False


def test_add_set_same_weight_twice_in_session_is_pr_only_once():
    # Ayni antrenmanda daha once girilen calisma setleri "onceki rekor"un
    # parcasi: ikinci ayni set yeni rekor DEGIL.
    state = core.default_state()
    state["history"] = [make_history_session("Deadlift", [make_set(140, 3)])]
    core.start_session(state)
    core.add_exercise_to_session(state, "Deadlift")
    assert core.add_set(state, 0, weight=150, reps=3) is True
    assert core.add_set(state, 0, weight=150, reps=3) is False
    assert core.add_set(state, 0, weight=152.5, reps=3) is True


def test_estimated_1rm_epley_and_edge_cases():
    assert core.estimated_1rm(100, 1) == 100
    assert abs(core.estimated_1rm(100, 5) - 100 * (1 + 5 / 30)) < 1e-9
    assert core.estimated_1rm(0, 5) == 0.0
    assert core.estimated_1rm(100, 0) == 0.0
    assert core.estimated_1rm(100, 40) == core.estimated_1rm(100, 12)


def test_add_set_e1rm_pr_with_lower_weight_more_reps():
    state = core.default_state()
    state["history"] = [make_history_session("Bench", [make_set(100, 5)])]
    core.start_session(state)
    core.add_exercise_to_session(state, "Bench")
    # 95 x 8 -> 95*(1+8/30)=120.3 > 100*(1+5/30)=116.7 : agirlik PR degil, 1TM PR
    assert core.add_set(state, 0, weight=95, reps=8) is True
    # 100 x 3 -> 110 < 120.3 ve agirlik rekoru degil
    assert core.add_set(state, 0, weight=100, reps=3) is False


def test_add_set_first_time_exercise_is_never_pr():
    state = core.default_state()
    core.start_session(state)
    core.add_exercise_to_session(state, "Squat")
    assert core.add_set(state, 0, weight=100, reps=5) is False


def test_remove_set_returns_set_and_restore_puts_it_back():
    state = core.default_state()
    core.start_session(state)
    core.add_exercise_to_session(state, "Squat")
    core.add_set(state, 0, 100, 5)
    core.add_set(state, 0, 110, 4, rir=2)
    core.add_set(state, 0, 120, 3)
    removed = core.remove_set(state, 0, 1)
    assert removed["weight"] == 110 and removed["rir"] == 2
    assert [x["weight"] for x in state["activeSession"]["exercises"][0]["sets"]] == [100, 120]
    core.restore_set(state, 0, 1, removed)
    assert [x["weight"] for x in state["activeSession"]["exercises"][0]["sets"]] == [100, 110, 120]
    core.restore_set(state, 0, 99, {"weight": 1.0, "reps": 1})  # tasan indeks sona eklenir
    assert state["activeSession"]["exercises"][0]["sets"][-1]["weight"] == 1.0


def test_update_set_changes_values_keeps_warmup_and_validates():
    state = core.default_state()
    core.start_session(state)
    core.add_exercise_to_session(state, "Squat")
    core.add_set(state, 0, 60, 8, is_warmup=True, rir=3)
    core.update_set(state, 0, 0, 65, 6, rir=None)
    st = state["activeSession"]["exercises"][0]["sets"][0]
    assert st["weight"] == 65 and st["reps"] == 6 and st["isWarmup"] is True and "rir" not in st
    core.update_set(state, 0, 0, 0, 10, rir=1)  # 0 kg gecerli
    assert st["weight"] == 0 and st["rir"] == 1
    for bad in [(-1, 5), (50, 0), (float("inf"), 5)]:
        try:
            core.update_set(state, 0, 0, *bad)
            assert False, "ValueError bekleniyordu"
        except ValueError:
            pass
    assert st["weight"] == 0 and st["reps"] == 10  # gecersiz girdi seti degistirmedi


def test_rest_seconds_clamped_and_repaired():
    assert core.clamp_rest_seconds(None) == 90
    assert core.clamp_rest_seconds("abc") == 90
    assert core.clamp_rest_seconds(5) == 15
    assert core.clamp_rest_seconds(99999) == 600
    assert core.clamp_rest_seconds(120) == 120
    st = core.sanitize_state({"settings": {"restSeconds": -3}})
    assert st["settings"]["restSeconds"] == 15
    assert core.default_state()["settings"]["restSeconds"] == 90
    assert core.sanitize_state({})["settings"]["restSeconds"] == 90


def test_add_set_warmup_never_counts_as_pr():
    state = core.default_state()
    core.start_session(state)
    core.add_exercise_to_session(state, "Squat")
    is_pr = core.add_set(state, 0, weight=200, reps=1, is_warmup=True)
    assert is_pr is False


def test_remove_set():
    state = core.default_state()
    core.start_session(state)
    core.add_exercise_to_session(state, "Squat")
    core.add_set(state, 0, 100, 5)
    core.add_set(state, 0, 105, 5)
    core.remove_set(state, 0, 0)
    sets = state["activeSession"]["exercises"][0]["sets"]
    assert len(sets) == 1
    assert sets[0]["weight"] == 105


def test_finish_session_moves_to_history():
    state = core.default_state()
    core.start_session(state)
    core.add_exercise_to_session(state, "Squat")
    core.add_set(state, 0, 100, 5)
    core.finish_session(state)
    assert state["activeSession"] is None
    assert len(state["history"]) == 1
    assert state["history"][0]["exercises"][0]["name"] == "Squat"


def test_finish_session_with_no_exercises_is_discarded_not_saved():
    # KOK NEDEN: bos bir antrenmani (hic hareket eklenmeden "Bitir"e basilirsa)
    # gecmise kaydetmek anlamsiz gecmis kayitlari biriktirir.
    state = core.default_state()
    core.start_session(state)
    core.finish_session(state)
    assert state["activeSession"] is None
    assert state["history"] == []


def test_discard_session_does_not_touch_history():
    state = core.default_state()
    core.start_session(state)
    core.add_exercise_to_session(state, "Squat")
    core.add_set(state, 0, 100, 5)
    core.discard_session(state)
    assert state["activeSession"] is None
    assert state["history"] == []


def test_remove_history_session():
    state = core.default_state()
    state["history"] = [
        make_history_session("A", [make_set(10, 1)], session_id="keep"),
        make_history_session("B", [make_set(10, 1)], session_id="drop"),
    ]
    core.remove_history_session(state, "drop")
    assert [s["id"] for s in state["history"]] == ["keep"]


# ---------------------------------------------------------------------------
# suggested_weight_for (cift ilerleme mantigi)
# ---------------------------------------------------------------------------
def test_suggested_weight_below_floor_keeps_same_weight():
    state = core.default_state()
    state["history"] = [make_history_session("Bench Press", [make_set(80, 4)])]  # hedef min 6, 4 < 6
    result = core.suggested_weight_for(state, "Bench Press", target_min=6, target_max=8)
    assert result["weight"] == 80 and result["reason"] == "below"


def test_suggested_weight_at_ceiling_increments():
    state = core.default_state()
    state["settings"]["progressionSessions"] = 1
    state["history"] = [make_history_session("Bench Press", [make_set(80, 8), make_set(80, 9)])]
    result = core.suggested_weight_for(state, "Bench Press", target_min=6, target_max=8)
    assert result["reason"] == "ceiling"
    assert result["weight"] == 82.5  # Bench Press EXERCISE_INCREMENT'te yoksa "compound" varsayilan -> +2.5


def test_suggested_weight_in_range_keeps_same_weight():
    state = core.default_state()
    state["history"] = [make_history_session("Bench Press", [make_set(80, 7)])]
    result = core.suggested_weight_for(state, "Bench Press", target_min=6, target_max=8)
    assert result["weight"] == 80 and result["reason"] == "inrange"


def test_suggested_weight_ignores_deload_sessions():
    state = core.default_state()
    state["history"] = [
        make_history_session("Bench Press", [make_set(50, 8)], is_deload=True, session_id="d"),
        make_history_session("Bench Press", [make_set(80, 7)], session_id="normal"),
    ]
    result = core.suggested_weight_for(state, "Bench Press", target_min=6, target_max=8)
    assert result["weight"] == 80  # deload seansi atlanip normal seansa bakilmali


def test_suggested_weight_returns_none_with_no_history():
    state = core.default_state()
    assert core.suggested_weight_for(state, "Bench Press", 6, 8) is None


def test_suggested_weight_bodyweight_exercise_stays_same_at_ceiling():
    state = core.default_state()
    state["settings"]["progressionSessions"] = 1
    state["history"] = [make_history_session("Chin-up", [make_set(0, 10), make_set(0, 10)])]
    result = core.suggested_weight_for(state, "Chin-up", target_min=6, target_max=8)
    assert result["reason"] == "ceiling-bw"
    assert result["weight"] == 0  # bodyweight artis kategorisinde artis 0


# ---------------------------------------------------------------------------
# max_weight_for
# ---------------------------------------------------------------------------
def test_max_weight_for_ignores_warmup_and_other_exercises():
    state = core.default_state()
    state["history"] = [make_history_session("Squat", [
        make_set(200, 1, is_warmup=True),  # ısınma - sayılmamalı
        make_set(150, 5),
    ])]
    assert core.max_weight_for(state, "Squat") == 150
    assert core.max_weight_for(state, "Bilinmeyen Hareket") == 0


# ---------------------------------------------------------------------------
# Program gunu CRUD
# ---------------------------------------------------------------------------
def test_add_and_delete_program_day():
    state = core.default_state()
    day = core.add_program_day(state)
    assert len(state["program"]["days"]) == 1
    core.delete_program_day(state, day["id"])
    assert state["program"]["days"] == []


def test_move_program_day():
    state = core.default_state()
    d1 = core.add_program_day(state)
    d2 = core.add_program_day(state)
    core.move_program_day(state, d2["id"], -1)
    assert [d["id"] for d in state["program"]["days"]] == [d2["id"], d1["id"]]


def test_move_program_day_out_of_bounds_is_noop():
    state = core.default_state()
    d1 = core.add_program_day(state)
    core.move_program_day(state, d1["id"], -1)  # zaten en basta, disariya cikilamaz
    assert state["program"]["days"] == [d1]


def test_duplicate_program_day():
    state = core.default_state()
    d1 = core.add_program_day(state)
    core.set_day_exercise_target(state, d1["id"], "Squat", target_sets=3)
    copy_day = core.duplicate_program_day(state, d1["id"])
    assert copy_day["name"] == d1["name"] + " (Kopya)"
    assert len(state["program"]["days"]) == 2
    assert copy_day["exercises"][0]["name"] == "Squat"
    # kopya bagimsiz olmali (referans paylasilmamali)
    copy_day["exercises"][0]["targetSets"] = 99
    assert d1["exercises"][0]["targetSets"] == 3


def test_set_day_exercise_target_adds_then_updates():
    state = core.default_state()
    day = core.add_program_day(state)
    core.set_day_exercise_target(state, day["id"], "Squat", target_sets=3, target_reps_min=6)
    assert len(day["exercises"]) == 1
    assert day["exercises"][0]["targetSets"] == 3

    core.set_day_exercise_target(state, day["id"], "Squat", target_sets=5)
    assert len(day["exercises"]) == 1  # ayni isim -> guncellenmeli, yeni satir eklenmemeli
    assert day["exercises"][0]["targetSets"] == 5
    assert day["exercises"][0]["targetRepsMin"] is None  # yeni cagri eski degeri TASIMAZ, tamamen yeniden yazar


def test_set_day_exercise_target_updates_active_session_live():
    # KOK NEDEN regresyon: aktif bir antrenmanda hedef degistirilince o anki
    # seansa da yansimali (bkz. set_day_exercise_target sonundaki not).
    state = core.default_state()
    day = core.add_program_day(state)
    core.set_day_exercise_target(state, day["id"], "Squat", target_sets=3)
    core.start_session(state, day_id=day["id"])
    core.set_day_exercise_target(state, day["id"], "Squat", target_sets=5)
    assert state["activeSession"]["exercises"][0]["targetSets"] == 5


def test_move_day_exercise():
    # UX (kullanicidan gelen istek - "eklediğim hareketlerin yerlerini
    # nasıl değiştirebilirim") - move_program_day ile AYNI desen, tek bir
    # gunun KENDI hareket listesi icinde.
    state = core.default_state()
    day = core.add_program_day(state)
    core.set_day_exercise_target(state, day["id"], "Squat", target_sets=3)
    core.set_day_exercise_target(state, day["id"], "Bench Press", target_sets=3)
    core.move_day_exercise(state, day["id"], 1, -1)
    assert [e["name"] for e in day["exercises"]] == ["Bench Press", "Squat"]


def test_move_day_exercise_out_of_bounds_is_noop():
    state = core.default_state()
    day = core.add_program_day(state)
    core.set_day_exercise_target(state, day["id"], "Squat", target_sets=3)
    core.move_day_exercise(state, day["id"], 0, -1)  # zaten en basta
    assert [e["name"] for e in day["exercises"]] == ["Squat"]
    core.move_day_exercise(state, day["id"], 0, 1)  # zaten TEK eleman, disariya cikamaz
    assert [e["name"] for e in day["exercises"]] == ["Squat"]


def test_move_day_exercise_unknown_day_is_noop():
    state = core.default_state()
    core.move_day_exercise(state, "olmayan-id", 0, 1)  # hata firlatmamali


def test_set_day_exercise_target_note_saved_and_updated():
    # UX (kullanicidan gelen istek - "bazı hareketlere not eklemek
    # istiyorum").
    state = core.default_state()
    day = core.add_program_day(state)
    core.set_day_exercise_target(state, day["id"], "Squat", target_sets=3,
                                  note="dizleri dışarı doğru it")
    assert day["exercises"][0]["note"] == "dizleri dışarı doğru it"

    # not GONDERILMEZSE (None) - obj yine SIFIRDAN kuruldugu icin eski not
    # KORUNMAZ, None olur. Bu, targetRepsMin gibi diger tum alanlarla AYNI
    # ("yeni cagri eski degeri tasimaz") davranis - UI (open_target_editor)
    # notu HER ZAMAN (degismemis olsa bile) geri gonderdigi icin gercek
    # kullanimda bu bir sorun yaratmaz.
    core.set_day_exercise_target(state, day["id"], "Squat", target_sets=5)
    assert day["exercises"][0]["note"] is None


def test_set_day_exercise_target_empty_note_stored_as_none():
    # UI, bos bir not kutusunu note="" olarak gonderir (strip() sonrasi) -
    # bunun disariya "" olarak degil None olarak sizmasi, "not var mi"
    # kontrollerini (ex.get("note")) sadece bos-string kontrolu YAPMADAN
    # dogru calistirir.
    state = core.default_state()
    day = core.add_program_day(state)
    core.set_day_exercise_target(state, day["id"], "Squat", target_sets=3, note="")
    assert day["exercises"][0]["note"] is None


def test_start_session_carries_exercise_note():
    # UX (kullanicidan gelen istek): not, antrenman SIRASINDA da
    # gorunebilsin diye aktif seansa da tasinmali.
    state = core.default_state()
    day = core.add_program_day(state)
    core.set_day_exercise_target(state, day["id"], "Squat", target_sets=3,
                                  note="dizleri dışarı doğru it")
    core.start_session(state, day_id=day["id"])
    assert state["activeSession"]["exercises"][0]["note"] == "dizleri dışarı doğru it"


def test_remove_exercise_from_day():
    state = core.default_state()
    day = core.add_program_day(state)
    core.set_day_exercise_target(state, day["id"], "Squat", target_sets=3)
    core.remove_exercise_from_day(state, day["id"], 0)
    assert day["exercises"] == []


def test_all_exercise_names_includes_library_and_history():
    state = core.default_state()
    state["library"] = ["Özel Egzersiz"]
    state["history"] = [make_history_session("Tarihi Hareket", [make_set(10, 1)])]
    names = core.all_exercise_names(state)
    assert "Özel Egzersiz" in names
    assert "Tarihi Hareket" in names
    assert "Bench Press" in names  # DEFAULT_EXERCISES'ten


# ---------------------------------------------------------------------------
# rir_badge_info
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("rir,target_rir,expected_kind", [
    (4, 2, "easy"),      # cok kolay - hedeften 2+ fazla
    (0, 2, "hard"),      # cok zor - hedeften 2+ az
    (2, 2, "ontarget"),  # tam hedefte
])
def test_rir_badge_info_kinds(rir, target_rir, expected_kind):
    s = make_set(100, 5, rir=rir)
    ex = {"targetRIR": target_rir}
    badge = core.rir_badge_info(s, ex)
    assert badge["kind"] == expected_kind


def test_rir_badge_info_neutral_without_target():
    s = make_set(100, 5, rir=3)
    badge = core.rir_badge_info(s, {})
    assert badge["kind"] == "neutral"


def test_rir_badge_info_none_without_rir_logged():
    s = make_set(100, 5)  # rir hic girilmemis
    assert core.rir_badge_info(s, {"targetRIR": 2}) is None


# ---------------------------------------------------------------------------
# history_exercise_compare
# ---------------------------------------------------------------------------
def test_history_exercise_compare_no_sets_with_target():
    ex = {"name": "Squat", "sets": [], "targetSets": 3}
    result = core.history_exercise_compare(ex)
    assert result["delta"] == ("none", "SET GİRİLMEDİ")


def test_history_exercise_compare_weight_target_up():
    ex = {"name": "Squat", "sets": [make_set(105, 5)], "targetWeight": 100}
    result = core.history_exercise_compare(ex)
    assert result["delta"][0] == "up"
    assert result["weightDiffKg"] == 5


def test_history_exercise_compare_weight_target_eq():
    ex = {"name": "Squat", "sets": [make_set(100, 5)], "targetWeight": 100}
    result = core.history_exercise_compare(ex)
    assert result["delta"] == ("eq", "HEDEFTE")


def test_history_exercise_compare_reps_target_reached_ceiling():
    ex = {"name": "Squat", "sets": [make_set(100, 8), make_set(100, 9)],
          "targetRepsMin": 6, "targetRepsMax": 8}
    result = core.history_exercise_compare(ex)
    assert result["delta"][0] == "up"


def test_history_exercise_compare_reps_below_floor():
    ex = {"name": "Squat", "sets": [make_set(100, 4)], "targetRepsMin": 6, "targetRepsMax": 8}
    result = core.history_exercise_compare(ex)
    assert result["delta"][0] == "down"


def test_history_exercise_compare_sets_badge():
    ex = {"name": "Squat", "sets": [make_set(100, 5)], "targetSets": 3}
    result = core.history_exercise_compare(ex)
    assert result["setsBadge"] == (1, 3, "under")


# ---------------------------------------------------------------------------
# compute_all_prs / muscle_group_volume
# ---------------------------------------------------------------------------
def test_compute_all_prs_only_flags_new_maxima():
    state = core.default_state()
    state["history"] = [
        make_history_session("Squat", [make_set(100, 5)], started_at=1000, session_id="a"),
        make_history_session("Squat", [make_set(90, 5)], started_at=2000, session_id="b"),   # PR degil (dustu)
        make_history_session("Squat", [make_set(110, 5)], started_at=3000, session_id="c"),  # yeni PR
    ]
    prs = core.compute_all_prs(state)
    weights = [p["weight"] for p in prs if p["name"] == "Squat"]
    assert weights == [100, 110]


def test_muscle_group_volume_counts_working_sets_per_group():
    state = core.default_state()
    state["muscleGroups"] = {"Squat": ["Bacak"], "Bench Press": ["Göğüs"]}
    cur_key = core.period_key(ts(1000), "week")
    state["history"] = [make_history_session("Squat", [make_set(100, 5), make_set(100, 5)],
                                              started_at=1000)]
    result = core.muscle_group_volume(state, "week", cur_key)
    assert result == [("Bacak", 2)]


# ---------------------------------------------------------------------------
# weekly_tonnage_trend (UX incelemesi - Rapor ekrani trend grafigi)
# ---------------------------------------------------------------------------
def test_weekly_tonnage_trend_returns_requested_number_of_weeks_oldest_first():
    state = core.default_state()
    now = core.now_ms()
    trend = core.weekly_tonnage_trend(state, weeks=8, now_ms_value=now)
    assert len(trend) == 8
    starts = [p["weekStart"] for p in trend]
    assert starts == sorted(starts)  # en eski -> en yeni
    assert starts[-1] == core.period_key(now, "week")


def test_weekly_tonnage_trend_empty_weeks_are_zero_not_missing():
    state = core.default_state()
    now = core.now_ms()
    trend = core.weekly_tonnage_trend(state, weeks=4, now_ms_value=now)
    assert all(p["tonnage"] == 0 for p in trend)


def test_weekly_tonnage_trend_sums_sessions_into_correct_week():
    state = core.default_state()
    now = core.now_ms()
    week_ms = 7 * 24 * 60 * 60 * 1000
    cur_week_start = core.period_key(now, "week")
    prev_week_ts = cur_week_start - week_ms + 1000  # bir onceki haftanin icinde bir an
    state["history"] = [
        make_history_session("Squat", [make_set(100, 5)], started_at=now),          # bu hafta: 500kg
        make_history_session("Bench Press", [make_set(50, 10)], started_at=prev_week_ts),  # onceki hafta: 500kg
    ]
    trend = core.weekly_tonnage_trend(state, weeks=8, now_ms_value=now)
    assert trend[-1]["tonnage"] == 500  # bu hafta
    assert trend[-2]["tonnage"] == 500  # bir onceki hafta
    assert all(p["tonnage"] == 0 for p in trend[:-2])


def test_weekly_tonnage_trend_ignores_sessions_older_than_window():
    state = core.default_state()
    now = core.now_ms()
    week_ms = 7 * 24 * 60 * 60 * 1000
    too_old_ts = now - 20 * week_ms  # istenen pencerenin (8 hafta) cok disinda
    state["history"] = [make_history_session("Squat", [make_set(100, 5)], started_at=too_old_ts)]
    trend = core.weekly_tonnage_trend(state, weeks=8, now_ms_value=now)
    assert sum(p["tonnage"] for p in trend) == 0


# ---------------------------------------------------------------------------
# increment_for
# ---------------------------------------------------------------------------
def test_increment_for_known_categories():
    assert core.increment_for("Barbell Curl") == 1.25       # isolation
    assert core.increment_for("Bench Press") == 2.5          # compound
    assert core.increment_for("Chin-up") == 0                # bodyweight


def test_increment_for_unknown_exercise_defaults_to_compound():
    assert core.increment_for("Hic Tanimli Olmayan Hareket XYZ") == 2.5


def _state_with_exercise(name):
    st = core.default_state()
    st["program"]["days"] = [{"id": "d1", "name": "G", "exercises": [{"name": name}]}]
    st["history"] = [
        {"id": "h1", "startedAt": 1, "exercises": [{"name": name, "sets": [{"weight": 50, "reps": 8}]}]},
        {"id": "h2", "startedAt": 2, "exercises": [{"name": name, "sets": [{"weight": 55, "reps": 8}]}]},
    ]
    st["library"] = [name]
    st["muscleGroups"] = {name: ["Sırt"]}
    return st


def test_rename_exercise_updates_everywhere_and_keeps_sets():
    st = _state_with_exercise("Yanlis Isim")
    ok, _ = core.rename_exercise(st, "Yanlis Isim", "  Dogru Isim ")
    assert ok
    assert st["program"]["days"][0]["exercises"][0]["name"] == "Dogru Isim"
    assert [s["exercises"][0]["name"] for s in st["history"]] == ["Dogru Isim"] * 2
    assert st["history"][1]["exercises"][0]["sets"][0]["weight"] == 55
    assert st["library"] == ["Dogru Isim"]
    assert st["muscleGroups"] == {"Dogru Isim": ["Sırt"]}
    assert len(core.history_for_exercise(st, "Dogru Isim")) == 2
    assert core.history_for_exercise(st, "Yanlis Isim") == []


def test_rename_exercise_rejects_empty_same_and_conflict():
    st = _state_with_exercise("A")
    st["history"][0]["exercises"].append({"name": "B", "sets": []})
    assert core.rename_exercise(st, "A", "  ")[0] is False
    assert core.rename_exercise(st, "A", "A")[0] is False
    assert core.rename_exercise(st, "A", "B")[0] is False
    assert st["history"][0]["exercises"][0]["name"] == "A"  # hicbir sey degismedi


def test_rename_exercise_updates_active_session():
    st = _state_with_exercise("A")
    st["activeSession"] = {"exercises": [{"name": "A", "sets": []}]}
    assert core.rename_exercise(st, "A", "C")[0]
    assert st["activeSession"]["exercises"][0]["name"] == "C"


# ---------------------------------------------------------------------------
# Detayli inceleme duzeltmeleri (veri guvenligi + cekirdek mantik)
# ---------------------------------------------------------------------------
import json as _json
import threading as _threading


def test_save_state_bare_filename_works(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    core.save_state("s.json", core.default_state())
    assert (tmp_path / "s.json").exists()


def test_save_state_keeps_bak_of_previous_good_file(tmp_path):
    path = str(tmp_path / "st.json")
    a = core.default_state(); a["library"] = ["ilk"]
    core.save_state(path, a)
    b = core.default_state(); b["library"] = ["ikinci"]
    core.save_state(path, b)
    with open(path + ".bak", encoding="utf-8") as f:
        assert _json.load(f)["library"] == ["ilk"]


def test_load_state_falls_back_to_bak_when_main_is_truncated(tmp_path):
    path = str(tmp_path / "st.json")
    a = core.default_state(); a["library"] = ["ilk"]
    core.save_state(path, a)
    b = core.default_state(); b["library"] = ["ikinci"]
    core.save_state(path, b)
    with open(path, "w", encoding="utf-8") as f:
        f.write("")  # yarim kalmis/bos dosya
    state, is_new, recovered = core.load_state(path)
    assert state["library"] == ["ilk"] and recovered is True and is_new is False


def test_stale_write_does_not_overwrite_newer(tmp_path):
    path = str(tmp_path / "st.json")
    old_seq = core.next_write_seq()
    new_seq = core.next_write_seq()
    assert core.write_json_atomic(path, '{"v": "yeni"}', new_seq) is True
    assert core.write_json_atomic(path, '{"v": "eski"}', old_seq) is False
    with open(path, encoding="utf-8") as f:
        assert _json.load(f) == {"v": "yeni"}


def test_concurrent_saves_always_leave_valid_json(tmp_path):
    path = str(tmp_path / "st.json")
    def work(n):
        for i in range(20):
            st = core.default_state(); st["library"] = [f"t{n}-{i}"]
            core.save_state(path, st)
    ts = [_threading.Thread(target=work, args=(n,)) for n in range(4)]
    [t.start() for t in ts]; [t.join() for t in ts]
    with open(path, encoding="utf-8") as f:
        assert isinstance(_json.load(f), dict)
    assert not [f for f in os.listdir(tmp_path) if f.endswith(".tmp")]


def test_load_state_out_of_range_font_scale_is_repaired_not_wiped(tmp_path):
    path = str(tmp_path / "st.json")
    st = core.default_state()
    st["settings"]["fontScale"] = 3
    st["history"] = [{"id": "h", "startedAt": 5, "exercises": [{"name": "A", "sets": [{"weight": 5, "reps": 5}]}]}]
    with open(path, "w", encoding="utf-8") as f:
        _json.dump(st, f)
    loaded, _, recovered = core.load_state(path)
    assert recovered is False
    assert loaded["settings"]["fontScale"] == 1.0
    assert len(loaded["history"]) == 1


def test_load_state_never_overwrites_file_it_cannot_move(tmp_path, monkeypatch):
    path = str(tmp_path / "st.json")
    with open(path, "w", encoding="utf-8") as f:
        f.write("{bozuk")
    monkeypatch.setattr(core.os, "replace", lambda *a, **k: (_ for _ in ()).throw(OSError("x")))
    state, _, recovered = core.load_state(path)
    assert recovered is True
    with open(path, encoding="utf-8") as f:
        assert f.read() == "{bozuk"          # orijinale dokunulmadi
    monkeypatch.undo()
    core._SAVE_BLOCKED.discard(path)


def test_sanitize_state_fills_missing_keys_and_none_weights():
    raw = {"history": [{"exercises": [{"name": " Squat ", "sets": [
        {"weight": None, "reps": 5}, {"reps": 3}, {"weight": 50}, "x"]}]}],
        "program": {"days": []}, "library": [], "activeSession": None}
    st = core.sanitize_state(raw)
    sess = st["history"][0]
    assert sess["id"] and sess["startedAt"] == 0
    assert sess["exercises"][0]["name"] == "Squat"
    assert [s["weight"] for s in sess["exercises"][0]["sets"]] == [0.0, 0.0]  # tekrari olmayanlar atildi
    assert st["muscleGroups"] and st["bodyweightLog"] == [] and st["settings"]["weightUnit"] == "kg"
    assert core.session_tonnage(sess) == 0.0   # artik cokmuyor
    core.validate_state_schema(st)


def test_prepare_import_rejects_non_tonaj_json_and_repairs_old_backup():
    import pytest
    with pytest.raises(ValueError, match="eksik alan"):
        core.prepare_import({"foo": 1})
    old = {"history": [], "program": {"days": [{"id": "d", "name": "G", "exercises": [{"name": "A"}]}]},
           "library": [], "activeSession": None}      # muscleGroups/settings/bodyweightLog yok
    st = core.prepare_import(old)
    core.set_day_exercise_target(st, "d", "A", muscle_groups=["Sırt"])   # eskiden KeyError
    assert st["muscleGroups"]["A"] == ["Sırt"]


def test_make_safety_copy_keeps_only_last_three(tmp_path):
    path = str(tmp_path / "st.json")
    core.save_state(path, core.default_state())
    import time as _t
    for i in range(5):
        core.make_safety_copy(path, "pre-import")
        _t.sleep(1.01)
    copies = [f for f in os.listdir(tmp_path) if ".pre-import-" in f]
    assert len(copies) == 3


def test_start_session_does_not_discard_active_session():
    st = core.default_state()
    st["program"]["days"] = [{"id": "d", "name": "n", "exercises": [{"name": "Squat"}]}]
    core.start_session(st, "d")
    core.add_set(st, 0, 100, 5)
    again = core.start_session(st, "d")
    assert again is st["activeSession"]
    assert len(st["activeSession"]["exercises"][0]["sets"]) == 1


def test_add_set_zero_weight_ok_but_invalid_rejected():
    import pytest
    st = core.default_state()
    core.start_session(st); core.add_exercise_to_session(st, "Chin-up")
    core.add_set(st, 0, 0, 8)                       # vucut agirligi
    with pytest.raises(ValueError):
        core.add_set(st, 0, -5, 8)
    with pytest.raises(ValueError):
        core.add_set(st, 0, 20, 0)
    assert len(st["activeSession"]["exercises"][0]["sets"]) == 1


def test_exercise_names_are_normalized_and_case_resolved():
    st = core.default_state()
    core.start_session(st)
    assert core.add_exercise_to_session(st, "squat ") is True
    assert core.add_exercise_to_session(st, "  SQUAT") is False
    assert [e["name"] for e in st["activeSession"]["exercises"]] == ["Squat"]


def test_finish_session_without_working_sets_is_not_saved():
    st = core.default_state()
    st["program"]["days"] = [{"id": "d", "name": "n", "exercises": [{"name": "Squat"}]}]
    core.start_session(st, "d")
    assert core.finish_session(st) is False and st["history"] == [] and st["activeSession"] is None
    core.start_session(st, "d"); core.add_set(st, 0, 60, 5, is_warmup=True)
    assert core.finish_session(st) is False and st["history"] == []
    core.start_session(st, "d"); core.add_set(st, 0, 60, 5)
    assert core.finish_session(st) is True and len(st["history"]) == 1


def test_rename_keeps_increment_category_and_hides_renamed_default():
    st = _state_with_exercise("Barbell Curl")           # hazir hareket
    ok, _ = core.rename_exercise(st, "Barbell Curl", "Benim Curl")
    assert ok
    assert core.increment_for("Benim Curl", st) == 2.5   # genel varsayilan adim
    # vucut agirligi kategorisi yeniden adlandirmada korunur (tekrar artirilir, adim 0)
    st2 = _state_with_exercise("Ab Wheel Rollout")
    assert core.rename_exercise(st2, "Ab Wheel Rollout", "Benim Ab Wheel")[0]
    assert core.increment_for("Benim Ab Wheel", st2) == 0
    assert "Barbell Curl" not in core.all_exercise_names(st)
    assert core.rename_exercise(st, "Benim Curl", "Barbell Curl")[0]   # geri donunce tekrar gorunur
    assert "Barbell Curl" in core.all_exercise_names(st)


def test_rename_to_case_variant_merges_into_existing_name():
    st = _state_with_exercise("squat")
    ok, _ = core.rename_exercise(st, "squat", "SQUAT ")
    assert ok and st["history"][0]["exercises"][0]["name"] == "Squat"


def test_weekly_trend_survives_dst_timezone(monkeypatch):
    import time as _t
    monkeypatch.setenv("TZ", "Europe/Berlin"); _t.tzset()
    try:
        st = core.default_state()
        sess_ts = int(datetime_ts(2026, 10, 20, 12))
        st["history"] = [{"id": "a", "startedAt": sess_ts, "exercises": [
            {"name": "A", "sets": [{"weight": 100, "reps": 10}]}]}]
        trend = core.weekly_tonnage_trend(st, weeks=3, now_ms_value=sess_ts + 3 * 86400 * 1000)
        assert sum(p["tonnage"] for p in trend) == 1000.0
    finally:
        monkeypatch.delenv("TZ"); _t.tzset()


def datetime_ts(y, m, d, h):
    from datetime import datetime as _dt
    return _dt(y, m, d, h).timestamp() * 1000


def test_suggested_weight_ignores_light_backoff_sets():
    st = core.default_state()
    st["history"] = [{"id": "a", "startedAt": ts(2), "exercises": [{"name": "Bench Press", "sets": [
        {"weight": 100, "reps": 6}, {"weight": 60, "reps": 12}]}]}]
    r = core.suggested_weight_for(st, "Bench Press", 6, 8)
    assert r["weight"] == 100 and r["reason"] == "inrange"


def test_history_order_does_not_depend_on_list_order():
    st = core.default_state()
    new = {"id": "n", "startedAt": ts(200), "exercises": [{"name": "A", "sets": [{"weight": 60, "reps": 8}]}]}
    old = {"id": "o", "startedAt": ts(100), "exercises": [{"name": "A", "sets": [{"weight": 50, "reps": 8}]}]}
    st["history"] = [old, new]        # bozuk sira
    st["settings"]["progressionSessions"] = 1
    assert [p["max"] for p in core.history_for_exercise(st, "A")] == [50, 60]
    assert core.suggested_weight_for(st, "A", 8, 8)["weight"] == 62.5


def test_set_day_exercise_target_copies_muscle_group_list():
    st = core.default_state()
    st["program"]["days"] = [{"id": "d", "name": "n", "exercises": []}]
    groups = ["Sırt"]
    core.set_day_exercise_target(st, "d", "A", muscle_groups=groups)
    groups.append("Biceps")
    assert st["muscleGroups"]["A"] == ["Sırt"]


# ---------------------------------------------------------------------------
# Yeni artis kurallari (RIR'siz): hedef set, tavan, N antrenman, plato, adim
# ---------------------------------------------------------------------------
def _hist(name, sessions, **kw):
    """sessions: en ESKIDEN yeniye [[(agirlik, tekrar), ...], ...]"""
    return [make_history_session(name, [make_set(w, r) for w, r in sets],
                                 started_at=1000 + i, session_id=f"s{i}", **kw)
            for i, sets in enumerate(sessions)]


def test_progression_needs_two_sessions_by_default():
    st = core.default_state()
    st["history"] = _hist("Leg Press", [[(100, 12)] * 3])
    r = core.suggested_weight_for(st, "Leg Press", 8, 12, 3)
    assert r["reason"] == "ceiling-wait" and r["weight"] == 100 and r["streak"] == 1 and r["need"] == 2
    st["history"] = _hist("Leg Press", [[(100, 12)] * 3, [(100, 12)] * 3])
    r = core.suggested_weight_for(st, "Leg Press", 8, 12, 3)
    assert r["reason"] == "ceiling" and r["weight"] == 102.5 and r["streak"] == 2


def test_progression_setting_one_session_increments_immediately():
    st = core.default_state()
    st["settings"]["progressionSessions"] = 1
    st["history"] = _hist("Leg Press", [[(100, 12)] * 3])
    assert core.suggested_weight_for(st, "Leg Press", 8, 12, 3)["reason"] == "ceiling"


def test_progression_requires_all_target_sets_at_top_weight():
    st = core.default_state()
    st["history"] = _hist("Leg Press", [[(100, 12)] * 3, [(100, 12)] * 2])
    r = core.suggested_weight_for(st, "Leg Press", 8, 12, 3)
    assert r["reason"] == "incomplete" and r["sets_done"] == 2 and r["sets_target"] == 3
    # hedef set girilmemisse set sarti uygulanmaz
    r = core.suggested_weight_for(st, "Leg Press", 8, 12, None)
    assert r["reason"] == "ceiling"


def test_progression_streak_broken_by_weight_change_or_missed_ceiling():
    st = core.default_state()
    st["history"] = _hist("Leg Press", [[(95, 12)] * 3, [(100, 12)] * 3])   # onceki farkli agirlik
    assert core.suggested_weight_for(st, "Leg Press", 8, 12, 3)["reason"] == "ceiling-wait"
    st["history"] = _hist("Leg Press", [[(100, 10)] * 3, [(100, 12)] * 3])  # onceki tavanda degil
    assert core.suggested_weight_for(st, "Leg Press", 8, 12, 3)["reason"] == "ceiling-wait"


def test_progression_after_increase_streak_restarts():
    st = core.default_state()
    st["history"] = _hist("Leg Press", [[(100, 12)] * 3, [(100, 12)] * 3, [(102.5, 12)] * 3])
    r = core.suggested_weight_for(st, "Leg Press", 8, 12, 3)
    assert r["reason"] == "ceiling-wait" and r["weight"] == 102.5 and r["streak"] == 1


def test_plateau_flag_after_three_sessions_without_new_best():
    st = core.default_state()
    # 27,27,27: ayni agirlikta 3 antrenmandir yeni en iyi yok -> uyari (agirlik ayni)
    st["history"] = _hist("Row", [[(60, 9)] * 3] * 3)
    r = core.suggested_weight_for(st, "Row", 8, 12, 3)
    assert r["plateau"] is True and r["reason"] == "inrange" and r["weight"] == 60
    # son antrenman yeni en iyi -> gelisiyor, uyari yok
    st["history"] = _hist("Row", [[(60, 9)] * 3, [(60, 9)] * 3, [(60, 10)] * 3])
    r = core.suggested_weight_for(st, "Row", 8, 12, 3)
    assert r["plateau"] is False and r["since_best"] == 0
    # en iyi bir onceki antrenmandaydi (27,28,27): sadece 1 antrenman gecti, uyari yok
    st["history"] = _hist("Row", [[(60, 9)] * 3, [(60, 10), (60, 9), (60, 9)], [(60, 9)] * 3])
    assert core.suggested_weight_for(st, "Row", 8, 12, 3)["plateau"] is False
    # 2 antrenmandan az: uyari yok
    st["history"] = _hist("Row", [[(60, 9)] * 3] * 2)
    assert core.suggested_weight_for(st, "Row", 8, 12, 3)["plateau"] is False


def test_custom_increment_step_used_and_carried_on_rename():
    st = core.default_state()
    assert core.increment_for("Leg Press", st) == 2.5
    core.set_increment_step(st, "Leg Press", 5)
    assert core.increment_for("Leg Press", st) == 5
    st["history"] = _hist("Leg Press", [[(60, 12)] * 3, [(60, 12)] * 3])
    assert core.suggested_weight_for(st, "Leg Press", 8, 12, 3)["weight"] == 65
    ok, _ = core.rename_exercise(st, "Leg Press", "Hack Squat")
    assert ok and core.increment_for("Hack Squat", st) == 5
    assert "Leg Press" not in st["incrementSteps"], "eski ad kayitta kalmamali"
    core.set_increment_step(st, "Hack Squat", None)
    assert core.increment_for("Hack Squat", st) == 2.5
    for bad in (0, -1, 999, "x"):
        try:
            core.set_increment_step(st, "Hack Squat", bad)
            assert False
        except ValueError:
            pass


def test_custom_step_makes_bodyweight_exercise_loadable():
    st = core.default_state()
    core.set_increment_step(st, "Chin-up", 2.5)
    st["history"] = _hist("Chin-up", [[(0, 8)] * 3, [(0, 8)] * 3])
    r = core.suggested_weight_for(st, "Chin-up", 6, 8, 3)
    assert r["reason"] == "ceiling" and r["weight"] == 2.5


def test_sanitize_repairs_increment_steps_and_progression_setting():
    st = core.sanitize_state({"incrementSteps": {"A": 5, "B": -1, "C": "x", "D": 500},
                              "settings": {"progressionSessions": 7}})
    assert st["incrementSteps"] == {"A": 5.0}
    assert st["settings"]["progressionSessions"] == 2
    assert core.sanitize_state({"settings": {"progressionSessions": 1}})["settings"]["progressionSessions"] == 1
    assert core.sanitize_state({"incrementSteps": [1]})["incrementSteps"] == {}
    assert core.default_state()["settings"]["progressionSessions"] == 2


def test_start_session_stores_suggestion_info_with_target_sets():
    st = core.default_state()
    day = core.add_program_day(st)
    core.set_day_exercise_target(st, day["id"], "Leg Press", target_sets=3, target_reps_min=8, target_reps_max=12)
    st["history"] = _hist("Leg Press", [[(100, 12)] * 3])
    sess = core.start_session(st, day["id"])
    ex = sess["exercises"][0]
    assert ex["suggestReason"] == "ceiling-wait" and ex["suggestedWeight"] == 100
    assert ex["suggestInfo"]["streak"] == 1 and ex["suggestInfo"]["need"] == 2 and ex["suggestInfo"]["sets_target"] == 3


def test_global_default_increment_used_for_all_non_bodyweight_exercises():
    st = core.default_state()
    assert core.increment_for("Barbell Curl", st) == 2.5      # eskiden izolasyon 1.25'ti
    assert core.increment_for("Squat", st) == 2.5
    assert core.increment_for("Ab Wheel Rollout", st) == 0   # vucut agirligi etkilenmez
    core.set_default_increment_kg(st, 5)
    assert core.increment_for("Barbell Curl", st) == 5
    assert core.increment_for("Ab Wheel Rollout", st) == 0
    core.set_increment_step(st, "Barbell Curl", 3.75)         # hareket ozeli onceliklidir
    assert core.increment_for("Barbell Curl", st) == 3.75
    assert core.increment_for("Squat", st) == 5


def test_free_increment_values_accepted_and_invalid_rejected():
    st = core.default_state()
    for good in (0.25, 3.75, 7.5, 12.5, 50):
        core.set_increment_step(st, "Squat", good)
        assert core.increment_for("Squat", st) == good
        core.set_default_increment_kg(st, good)
    for bad in (0, 0.1, -2, 51, None, "x"):
        for fn in (lambda v: core.set_increment_step(st, "Squat", v) if v is not None else (_ for _ in ()).throw(ValueError()),
                   lambda v: core.set_default_increment_kg(st, v)):
            try:
                fn(bad)
                assert False, bad
            except ValueError:
                pass


def test_default_increment_repaired_by_sanitize():
    assert core.sanitize_state({})["settings"]["defaultIncrementKg"] == 2.5
    assert core.sanitize_state({"settings": {"defaultIncrementKg": "x"}})["settings"]["defaultIncrementKg"] == 2.5
    assert core.sanitize_state({"settings": {"defaultIncrementKg": 999}})["settings"]["defaultIncrementKg"] == 2.5
    assert core.sanitize_state({"settings": {"defaultIncrementKg": 3.75}})["settings"]["defaultIncrementKg"] == 3.75


def test_suggestion_uses_global_default_step():
    st = core.default_state()
    core.set_default_increment_kg(st, 5)
    st["history"] = _hist("Cable Fly", [[(20, 12)] * 3, [(20, 12)] * 3])
    r = core.suggested_weight_for(st, "Cable Fly", 8, 12, 3)
    assert r["reason"] == "ceiling" and r["weight"] == 25 and r["step"] == 5


# ---------------------------------------------------------------------------
# "Agirlik arttirma zamanini soylemiyor" duzeltmesi: hedefsiz / programda olmayan hareket
# ---------------------------------------------------------------------------
def test_exercise_without_rep_range_uses_default_range_and_reaches_ceiling():
    st = core.default_state()
    st["history"] = _hist("Leg Press", [[(100, 12)] * 3, [(100, 12)] * 3])
    r = core.suggested_weight_for(st, "Leg Press", None, None, None)
    assert r["reason"] == "ceiling" and r["weight"] == 102.5 and r["default_range"] is True
    assert r["rep_max"] == 12


def test_default_range_never_gives_below_floor_warning():
    st = core.default_state()
    st["history"] = _hist("Squat", [[(120, 5)] * 5, [(120, 5)] * 5])   # 5x5 calisan, aralik girilmemis
    r = core.suggested_weight_for(st, "Squat", None, None, 5)
    assert r["reason"] == "inrange" and r["weight"] == 120


def test_only_min_target_is_treated_as_fixed_rep_target():
    st = core.default_state()
    st["history"] = _hist("Squat", [[(120, 5)] * 5, [(120, 5)] * 5])
    r = core.suggested_weight_for(st, "Squat", 5, None, 5)
    assert r["reason"] == "ceiling" and r["weight"] == 122.5 and r["default_range"] is False


def test_ad_hoc_exercise_added_to_session_gets_suggestion_from_history():
    st = core.default_state()
    st["history"] = _hist("Leg Press", [[(100, 12)] * 3, [(100, 12)] * 3])
    core.start_session(st)                       # serbest antrenman (program gunu yok)
    assert core.add_exercise_to_session(st, "leg press")      # yazim farki da eslesir
    ex = st["activeSession"]["exercises"][0]
    assert ex["name"] == "Leg Press"
    assert ex["suggestedWeight"] == 102.5 and ex["suggestReason"] == "ceiling"
    assert ex["suggestInfo"]["default_range"] is True


def test_ad_hoc_exercise_without_history_or_in_deload_has_no_suggestion():
    st = core.default_state()
    core.start_session(st)
    core.add_exercise_to_session(st, "Hiç Yapılmamış Hareket")
    assert "suggestedWeight" not in st["activeSession"]["exercises"][0]
    st = core.default_state()
    st["history"] = _hist("Leg Press", [[(100, 12)] * 3, [(100, 12)] * 3])
    day = core.add_program_day(st)
    core.start_session(st, day["id"], is_deload=True)
    core.add_exercise_to_session(st, "Leg Press")
    assert "suggestedWeight" not in st["activeSession"]["exercises"][0]


# ---------------------------------------------------------------------------
# Uyarlanabilir ilerleme: hedef profili, performansa gore adim, "Nasildi?",
# duraklama / geri cekilme, ara verme
# ---------------------------------------------------------------------------
def _hist_feel(name, sessions, feels):
    h = _hist(name, sessions)
    for sess, f in zip(h, feels):
        if f:
            sess["feel"] = f
    return h


def test_goal_profile_sets_default_rep_range():
    st = core.default_state()
    assert core.program_goal(st) == "hypertrophy"
    st["history"] = _hist("Squat", [[(100, 6)] * 3, [(100, 6)] * 3])
    # hipertrofi (8-12): 6 tekrar tavan degil
    assert core.suggested_weight_for(st, "Squat", None, None, 3)["reason"] == "inrange"
    core.set_program_goal(st, "strength")              # guc (3-6): 6 tekrar tavan
    r = core.suggested_weight_for(st, "Squat", None, None, 3)
    assert r["reason"] == "ceiling" and r["weight"] == 102.5 and r["goal"] == "strength"
    assert (r["rep_min"], r["rep_max"]) == (3, 6)
    core.set_program_goal(st, "mixed")
    r = core.suggested_weight_for(st, "Squat", None, None, 3)
    assert (r["rep_min"], r["rep_max"]) == (6, 10) and r["reason"] == "inrange"
    try:
        core.set_program_goal(st, "xyz")
        assert False
    except ValueError:
        pass


def test_explicit_target_overrides_goal_profile():
    st = core.default_state()
    core.set_program_goal(st, "strength")
    st["history"] = _hist("Curl", [[(20, 12)] * 3, [(20, 12)] * 3])
    r = core.suggested_weight_for(st, "Curl", 10, 12, 3)
    assert r["reason"] == "ceiling" and r["default_range"] is False


def test_big_overshoot_gives_two_steps_capped_at_ten_percent():
    st = core.default_state()
    # tavan 12, hep 15 yapilmis (3 ustu) -> 2 adim: 100 -> 105
    st["history"] = _hist("Leg Press", [[(100, 15)] * 3, [(100, 15)] * 3])
    r = core.suggested_weight_for(st, "Leg Press", 8, 12, 3)
    assert r["reason"] == "ceiling" and r["steps"] == 2 and r["weight"] == 105
    # hafif agirlikta %10 siniri: 20 kg'da 2.5 adim tek seferde (%12.5) -> 1 adim
    st["history"] = _hist("Fly", [[(20, 15)] * 3, [(20, 15)] * 3])
    r = core.suggested_weight_for(st, "Fly", 8, 12, 3)
    assert r["steps"] == 1 and r["weight"] == 22.5
    # tavan tam yakalandiysa 1 adim
    st["history"] = _hist("Leg Press", [[(100, 12)] * 3, [(100, 12)] * 3])
    assert core.suggested_weight_for(st, "Leg Press", 8, 12, 3)["steps"] == 1


def test_feel_hard_waits_one_more_session_easy_skips_waiting():
    st = core.default_state()
    st["history"] = _hist_feel("Bench", [[(80, 12)] * 3, [(80, 12)] * 3], [None, "hard"])
    r = core.suggested_weight_for(st, "Bench", 8, 12, 3)
    assert r["reason"] == "ceiling-wait" and r["need"] == 3 and r["feel"] == "hard"
    st["history"] = _hist_feel("Bench", [[(80, 12)] * 3] * 3, [None, None, "hard"])
    assert core.suggested_weight_for(st, "Bench", 8, 12, 3)["reason"] == "ceiling"   # sinirli bekleme
    st["history"] = _hist_feel("Bench", [[(80, 12)] * 3], ["easy"])
    r = core.suggested_weight_for(st, "Bench", 8, 12, 3)
    assert r["reason"] == "ceiling" and r["steps"] == 2 and r["weight"] == 85
    st["history"] = _hist_feel("Bench", [[(80, 12)] * 3], ["ok"])
    assert core.suggested_weight_for(st, "Bench", 8, 12, 3)["reason"] == "ceiling-wait"


def test_stall_backoff_after_four_sessions_without_new_best():
    st = core.default_state()
    st["history"] = _hist("Row", [[(60, 9)] * 3] * 4)
    r = core.suggested_weight_for(st, "Row", 8, 12, 3)
    assert r["reason"] == "backoff" and r["weight"] == 52.5 and r["plateau"] is True
    # 5 kg adimli makinede asagi adim katina yuvarlanir: 60*0.9=54 -> 50
    core.set_increment_step(st, "Row", 5)
    assert core.suggested_weight_for(st, "Row", 8, 12, 3)["weight"] == 50
    # geri cekildikten sonra (farkli agirlik) duraklama sayaci sifirlanir, dongu yok
    st["history"] = _hist("Row", [[(60, 9)] * 3] * 4 + [[(52.5, 11)] * 3])
    r = core.suggested_weight_for(st, "Row", 8, 12, 3)
    assert r["reason"] == "inrange" and r["weight"] == 52.5 and r["plateau"] is False


def test_stall_backoff_not_for_bodyweight():
    st = core.default_state()
    st["history"] = _hist("Ab Wheel Rollout", [[(0, 9)] * 3] * 5)
    r = core.suggested_weight_for(st, "Ab Wheel Rollout", 8, 12, 3)
    assert r["reason"] == "inrange" and r["weight"] == 0 and r["plateau"] is True


def test_return_after_break_reduces_weight():
    st = core.default_state()
    st["history"] = _hist("Squat", [[(100, 12)] * 3, [(100, 12)] * 3])
    last = st["history"][-1]["startedAt"]
    day = 86400000
    r = core.suggested_weight_for(st, "Squat", 8, 12, 3, now=last + 13 * day)
    assert r["reason"] == "ceiling"                    # 13 gun: normal
    r = core.suggested_weight_for(st, "Squat", 8, 12, 3, now=last + 15 * day)
    assert r["reason"] == "return" and r["weight"] == 95 and r["cut_pct"] == 5 and r["gap_days"] == 15
    r = core.suggested_weight_for(st, "Squat", 8, 12, 3, now=last + 40 * day)
    assert r["reason"] == "return" and r["weight"] == 90 and r["cut_pct"] == 10


def test_set_session_feel_and_sanitize():
    st = core.default_state()
    st["history"] = _hist("Squat", [[(100, 10)] * 3])
    sid = st["history"][0]["id"]
    assert core.set_session_feel(st, sid, "hard") and st["history"][0]["feel"] == "hard"
    assert core.set_session_feel(st, sid, None) and "feel" not in st["history"][0]
    assert core.set_session_feel(st, "yok", "ok") is False
    try:
        core.set_session_feel(st, sid, "super")
        assert False
    except ValueError:
        pass
    clean = core.sanitize_state({"history": [dict(st["history"][0], feel="bogus")],
                                 "program": {"days": [], "goal": "nope"},
                                 "settings": {"askFeel": "x"}})
    assert "feel" not in clean["history"][0]
    assert clean["program"]["goal"] == "hypertrophy"
    assert clean["settings"]["askFeel"] is True
    assert core.sanitize_state({"settings": {"askFeel": False}})["settings"]["askFeel"] is False
    assert core.sanitize_state({})["program"]["goal"] == "hypertrophy"


def test_floor_to_step_and_sessions_since_best_helpers():
    assert core._floor_to_step(54, 5) == 50
    assert core._floor_to_step(54, 2.5) == 52.5
    assert core._floor_to_step(52.5, 2.5) == 52.5
    recs = [{"weight": 60, "reps": r} for r in (27, 28, 27, 27)]
    assert core._sessions_since_best(recs) == 1
    recs = [{"weight": 60, "reps": 27}] * 4
    assert core._sessions_since_best(recs) == 3
    recs = [{"weight": 60, "reps": 27}, {"weight": 55, "reps": 40}]
    assert core._sessions_since_best(recs) == 0


# ---------------------------------------------------------------------------
# Asama 2: haftalik hacim, deload zamani, hareket gelisimi, rekor zaman cizelgesi
# ---------------------------------------------------------------------------
DAY = 86400000


def _sess(name, sets, days_ago, now, sid, deload=False, feel=None, extra=None):
    exs = [{"name": name, "sets": [{"weight": w, "reps": r} for w, r in sets]}]
    for n2, sets2 in (extra or []):
        exs.append({"name": n2, "sets": [{"weight": w, "reps": r} for w, r in sets2]})
    s = {"id": sid, "startedAt": now - int(days_ago * DAY), "isDeload": deload, "exercises": exs}
    if feel:
        s["feel"] = feel
    return s


def test_compute_all_prs_marks_first_record_and_recent_prs_excludes_it():
    st = core.default_state()
    st["history"] = [
        make_history_session("Squat", [make_set(100, 5)], started_at=1000, session_id="a"),
        make_history_session("Squat", [make_set(110, 5)], started_at=2000, session_id="b"),
        make_history_session("Bench", [make_set(80, 5)], started_at=3000, session_id="c"),
    ]
    prs = core.compute_all_prs(st)
    assert [(p["name"], p["first"]) for p in prs] == [("Squat", True), ("Squat", False), ("Bench", True)]
    assert [(p["name"], p["weight"]) for p in core.recent_prs(st)] == [("Squat", 110)]


def test_weekly_volume_status_rolling_seven_days_and_targets():
    st = core.default_state()
    now = core.now_ms()
    st["muscleGroups"] = {"Squat": ["Bacak"], "Bench": ["Göğüs"], "Row": ["Sırt"]}
    st["history"] = [
        _sess("Squat", [(100, 8)] * 12, 1, now, "a"),          # 12 set bacak (ok)
        _sess("Bench", [(80, 8)] * 4, 3, now, "b"),            # 4 set gogus (az)
        _sess("Bench", [(80, 8)] * 30, 9, now, "c"),           # 7 gunden eski: sayilmaz
        _sess("Row", [(60, 10)] * 3, 20, now, "d"),            # 28 gun icinde ama son 7'de yok -> 0
        _sess("Squat", [(60, 10)] * 50, 40, now, "e"),         # 28 gunden eski
    ]
    v = core.weekly_volume_status(st, now)
    assert v["range"] == (10, 20) and v["deload_week"] is False
    assert {i["group"]: (i["sets"], i["status"]) for i in v["items"]} == {
        "Bacak": (12, "ok"), "Göğüs": (4, "low"), "Sırt": (0, "low")}
    st["history"].append(_sess("Squat", [(100, 8)] * 10, 2, now, "f"))
    v = core.weekly_volume_status(st, now)
    assert {i["group"]: i["status"] for i in v["items"]}["Bacak"] == "high"   # 22 > 20
    core.set_program_goal(st, "strength")
    assert core.weekly_volume_status(st, now)["range"] == (6, 15)
    st["history"].append(_sess("Squat", [(50, 8)] * 2, 1, now, "g", deload=True))
    assert core.weekly_volume_status(st, now)["deload_week"] is True


def test_deload_advice_hard_limit_six_weeks():
    st = core.default_state()
    now = core.now_ms()
    st["history"] = [_sess("Squat", [(100, 8)] * 3, 7 * w + 1, now, f"s{w}") for w in range(6)]
    a = core.deload_advice(st, now)
    assert a["weeks"] == 6 and a["recommend"] is True
    assert "6 haftadır deload yapmadın" in a["reasons"][0]
    # 3 hafta: onerilmez
    st["history"] = [_sess("Squat", [(100, 8)] * 3, 7 * w + 1, now, f"s{w}") for w in range(3)]
    assert core.deload_advice(st, now)["recommend"] is False


def test_deload_advice_soft_needs_stall_or_hard_feel():
    st = core.default_state()
    now = core.now_ms()
    # 4 hafta, ilerleme var, zorlanma yok -> onerilmez
    st["history"] = [_sess("Squat", [(100, 8 + (3 - w))] * 3, 7 * w + 1, now, f"s{w}") for w in range(4)]
    assert core.deload_advice(st, now)["recommend"] is False
    # 4 hafta, son 3 antrenmanin 2'si cok zor -> oner
    st["history"][0]["feel"] = "hard"
    st["history"][1]["feel"] = "hard"
    a = core.deload_advice(st, now)
    assert a["recommend"] is True and a["hard_recent"] == 2
    assert any("çok zor" in r for r in a["reasons"])
    # 4 hafta, 2 hareket duraklamada -> oner
    st["history"] = [_sess("Squat", [(100, 9)] * 3, 7 * w + 1, now, f"s{w}",
                           extra=[("Bench", [(80, 9)] * 3)]) for w in range(4)]
    a = core.deload_advice(st, now)
    assert a["recommend"] is True and sorted(a["stalled"]) == ["Bench", "Squat"]


def test_deload_advice_quiet_after_recent_deload_and_snooze():
    st = core.default_state()
    now = core.now_ms()
    st["history"] = [_sess("Squat", [(100, 8)] * 3, 7 * w + 1, now, f"s{w}") for w in range(1, 8)]
    st["history"].append(_sess("Squat", [(60, 8)] * 2, 2, now, "dl", deload=True))
    assert core.deload_advice(st, now)["recommend"] is False          # 2 gun once deload
    st["history"] = [s for s in st["history"] if s["id"] != "dl"]
    assert core.deload_advice(st, now)["recommend"] is True
    core.snooze_deload(st, now)
    assert core.deload_advice(st, now)["recommend"] is False
    assert core.deload_advice(st, now + 8 * DAY)["recommend"] is True  # erteleme 7 gun
    # deload'dan sonraki haftalar sayilir (once yapilanlar degil)
    st = core.default_state()
    st["history"] = ([_sess("Squat", [(100, 8)] * 3, 7 * w + 1, now, f"a{w}") for w in range(2)] +
                     [_sess("Squat", [(60, 8)] * 2, 20, now, "dl", deload=True)] +
                     [_sess("Squat", [(100, 8)] * 3, 7 * w + 30, now, f"b{w}") for w in range(8)])
    assert core.deload_advice(st, now)["weeks"] == 2


def test_exercise_progress_status_and_change():
    st = core.default_state()
    now = core.now_ms()
    # 100x8 -> 105x8: yukselis
    st["history"] = [_sess("Squat", [(100 + 2.5 * i, 8)] * 3, 10 - 2 * i, now, f"s{i}") for i in range(4)]
    p = core.exercise_progress(st, "Squat", now)
    assert p["status"] == "up" and p["change_pct"] > 1 and p["sessions"] == 4 and p["metric"] == "e1rm"
    assert p["points"][0]["value"] == round(100 * (1 + 8 / 30), 1)
    assert [pt["top"] for pt in p["points"]] == [100, 102.5, 105, 107.5]      # eskiden yeniye
    # tek antrenman: yeni
    st["history"] = [_sess("Squat", [(100, 8)] * 3, 1, now, "x")]
    assert core.exercise_progress(st, "Squat", now)["status"] == "new"
    # ara verme
    st["history"] = [_sess("Squat", [(100, 8)] * 3, d, now, f"b{d}") for d in (20, 22)]
    assert core.exercise_progress(st, "Squat", now)["status"] == "break"
    # duraklama
    st["history"] = [_sess("Row", [(60, 9)] * 3, d, now, f"r{d}") for d in (1, 3, 5)]
    assert core.exercise_progress(st, "Row", now)["status"] == "stall"
    # dusus
    # (ayni agirlikta tekrar dususu = duraklama; dusus icin agirlik da dusmeli)
    st["history"] = [_sess("Row", [(w, r)] * 3, d, now, f"q{d}")
                     for d, w, r in ((7, 70, 10), (5, 70, 10), (3, 60, 9), (1, 60, 9))]
    p = core.exercise_progress(st, "Row", now)
    assert p["status"] == "down" and p["change_pct"] < -3
    # vucut agirligi: tekrarla olculur
    st["history"] = [_sess("Chin-up", [(0, r)] * 3, d, now, f"c{d}") for d, r in ((3, 6), (1, 8))]
    p = core.exercise_progress(st, "Chin-up", now)
    assert p["metric"] == "reps" and p["best"] == 8 and p["status"] == "up"
    assert core.exercise_progress(st, "Yok", now) is None


def test_progress_overview_sorted_by_last_session_and_skips_deload():
    st = core.default_state()
    now = core.now_ms()
    st["history"] = [_sess("Squat", [(100, 8)], 5, now, "a"), _sess("Bench", [(80, 8)], 1, now, "b"),
                     _sess("Curl", [(20, 8)], 2, now, "c", deload=True)]
    names = [p["name"] for p in core.progress_overview(st, now)]
    assert names == ["Bench", "Squat"]


# ---------------------------------------------------------------------------
# Program profilleri: goc, coklu program, kurallar, sablonlar
# ---------------------------------------------------------------------------
def test_old_single_program_migrates_to_profile_with_rules_from_settings():
    old = {"history": [], "library": [], "activeSession": None,
           "program": {"days": [{"id": "d1", "name": "Gün 1", "exercises": [{"name": "Squat", "targetSets": 3}]}]},
           "settings": {"progressionSessions": 1, "defaultIncrementKg": 5}}
    st = core.sanitize_state(old)
    p = st["program"]
    assert p["name"] == "Programım" and p["split"] == "custom" and p["id"]
    assert p["days"][0]["id"] == "d1" and p["days"][0]["exercises"][0]["name"] == "Squat"
    assert p["rules"] == {"progressionSessions": 1, "defaultIncrementKg": 5.0, "deloadWeeks": 6}
    assert st["programLibrary"] == []
    # yeniden sanitize: kimlik ve kurallar korunur (idempotent)
    st2 = core.sanitize_state(st)
    assert st2["program"]["id"] == p["id"] and st2["program"]["rules"] == p["rules"]


def test_program_rules_drive_engine_and_fallback_to_settings():
    st = core.default_state()
    assert "rules" not in st["program"]
    st["settings"]["progressionSessions"] = 1
    assert core.program_rules(st)["progressionSessions"] == 1          # eski davranis
    st = core.sanitize_state(st)
    core.set_program_rules(st, progressionSessions=2, defaultIncrementKg=5, deloadWeeks=4)
    st["settings"]["progressionSessions"] = 1                           # artik etkisiz
    st["history"] = _hist("Leg Press", [[(100, 12)] * 3])
    assert core.suggested_weight_for(st, "Leg Press", 8, 12, 3)["reason"] == "ceiling-wait"
    st["history"] = _hist("Leg Press", [[(100, 12)] * 3, [(100, 12)] * 3])
    assert core.suggested_weight_for(st, "Leg Press", 8, 12, 3)["weight"] == 105
    assert core.default_increment_kg(st) == 5
    for bad in ({"progressionSessions": 3}, {"defaultIncrementKg": 0}, {"deloadWeeks": 1}, {"foo": 1}):
        try:
            core.set_program_rules(st, **bad)
            assert False, bad
        except ValueError:
            pass


def test_deload_weeks_rule_controls_advice():
    st = core.sanitize_state(core.default_state())
    now = core.now_ms()
    st["history"] = [_sess("Squat", [(100, 8 + (3 - w))] * 3, 7 * w + 1, now, f"s{w}") for w in range(4)]
    assert core.deload_advice(st, now)["recommend"] is False          # varsayilan 6 hafta
    core.set_program_rules(st, deloadWeeks=4)
    a = core.deload_advice(st, now)
    assert a["recommend"] is True and "4 haftadır" in a["reasons"][0]


def test_build_program_from_templates_and_goal_targets():
    p = core.build_program("", "hypertrophy", "upperlower", 4)
    assert [d["name"] for d in p["days"]] == ["Üst A", "Alt A", "Üst B", "Alt B"]
    assert p["name"] == "Hipertrofi · Üst / Alt" and p["daysPerWeek"] == 4
    bench = p["days"][0]["exercises"][0]
    assert (bench["name"], bench["targetSets"], bench["targetRepsMin"], bench["targetRepsMax"]) == ("Bench Press", 3, 6, 10)
    curl = next(e for e in p["days"][0]["exercises"] if e["name"] == "Barbell Curl")
    assert (curl["targetRepsMin"], curl["targetRepsMax"]) == (10, 15)
    s = core.build_program("Güç", "strength", "ppl", 3)
    assert [d["name"] for d in s["days"]] == ["İtme A", "Çekme A", "Bacak A"]
    assert s["days"][2]["exercises"][0]["targetSets"] == 4 and s["days"][2]["exercises"][0]["targetRepsMax"] == 6
    assert s["rules"]["deloadWeeks"] == 5
    assert len(core.build_program("x", "mixed", "ppl", 6)["days"]) == 6
    assert len(core.build_program("x", "mixed", "full", 5)["days"]) == 3     # sablonda 3 gun var
    c = core.build_program("Benim", "mixed", "custom", 4)
    assert [d["name"] for d in c["days"]] == ["Gün 1", "Gün 2", "Gün 3", "Gün 4"]
    assert all(not d["exercises"] for d in c["days"])
    # sablondaki tum hareketler kutuphanede birebir var
    names = set(core.all_exercise_names(core.default_state()))
    for sp in core.SPLITS.values():
        for _, exs in sp["days"]:
            for n, _c in exs:
                assert n in names, n
    for bad in (("x", "nope", "full", 3), ("x", "mixed", "nope", 3), ("x", "mixed", "full", 0)):
        try:
            core.build_program(*bad)
            assert False
        except ValueError:
            pass


def test_multiple_programs_create_activate_rename_duplicate_delete():
    st = core.sanitize_state(core.default_state())
    first = st["program"]
    core.add_program_day(st)
    p2 = core.create_program(st, "Güç Dönemi", "strength", "upperlower", 4)
    assert st["program"]["id"] == p2["id"] and core.program_goal(st) == "strength"
    assert [p["id"] for p, a in core.all_programs(st)] == [p2["id"], first["id"]]
    assert st["programLibrary"][0]["days"], "eski program gunleriyle saklanmali"
    core.activate_program(st, first["id"])
    assert st["program"]["id"] == first["id"] and st["programLibrary"][0]["id"] == p2["id"]
    core.rename_program(st, p2["id"], "  Yaz  ")
    assert st["programLibrary"][0]["name"] == "Yaz"
    cp = core.duplicate_program(st, p2["id"])
    assert cp["name"] == "Yaz (Kopya)" and cp["id"] != p2["id"]
    assert {d["id"] for d in cp["days"]}.isdisjoint({d["id"] for d in st["programLibrary"][0]["days"]})
    core.delete_program(st, cp["id"])
    assert len(core.all_programs(st)) == 2
    for fn in (lambda: core.delete_program(st, first["id"]), lambda: core.rename_program(st, p2["id"], " "),
               lambda: core.activate_program(st, "yok")):
        try:
            fn()
            assert False
        except ValueError:
            pass
    # antrenman surerken program degistirilemez
    core.start_session(st)
    try:
        core.activate_program(st, p2["id"])
        assert False
    except ValueError:
        pass


def test_history_independent_of_program_switch():
    st = core.sanitize_state(core.default_state())
    st["history"] = _hist("Bench Press", [[(80, 12)] * 3, [(80, 12)] * 3])
    core.create_program(st, "", "hypertrophy", "upperlower", 4)
    assert core.suggested_weight_for(st, "Bench Press", 6, 10, 3)["reason"] == "ceiling"
    assert core.next_suggested_day_id(st) == st["program"]["days"][0]["id"]


def test_rules_summary_text():
    st = core.sanitize_state(core.default_state())
    core.set_program_rules(st, progressionSessions=1, defaultIncrementKg=5, deloadWeeks=5)
    rows = dict(core.rules_summary(st))
    assert "1 antrenmanda" in rows["Ağırlık artışı"] and "+5 kg" in rows["Ağırlık artışı"]
    assert "5 haftada" in rows["Deload"]


def test_sanitize_program_library_entries():
    st = core.sanitize_state({"programLibrary": [{"name": "", "days": "x", "goal": "zz"}, 5],
                              "program": {"days": []}})
    assert len(st["programLibrary"]) == 1
    p = st["programLibrary"][0]
    assert p["name"] == "Programım" and p["days"] == [] and p["goal"] == "hypertrophy" and p["rules"]
    assert core.sanitize_state({"programLibrary": "x"})["programLibrary"] == []


def test_programs_without_id_get_identity():
    # yeni kurulum: default_state programinda id yok -> Programlar penceresi cokmemeli
    st = core.default_state()
    assert "id" not in st["program"]
    progs = core.all_programs(st)
    assert progs[0][0]["id"] and progs[0][0]["name"] == "Programım"
    pid = core.active_program_id(st)
    assert pid == st["program"]["id"]
    st2 = core.default_state()
    old = st2["program"]
    core.create_program(st2, "Yeni", "hypertrophy", "full", 3)
    assert old in st2["programLibrary"] and old.get("id")
    core.activate_program(st2, old["id"])
    assert st2["program"] is old


def _upc_state():
    st = core.default_state()
    core.create_program(st, "P", "hypertrophy", "upperlower", 4)
    return st


def test_upcoming_workouts_order_and_count():
    st = _upc_state()
    days = st["program"]["days"]
    up = core.upcoming_workouts(st)
    assert [u["day"]["name"] for u in up] == ["Üst A", "Alt A", "Üst B", "Alt B"]
    assert [u["order"] for u in up] == [1, 2, 3, 4]
    # son yapilan gun Ust A ise sira Alt A'dan baslar
    st["history"].append({"id": "h1", "startedAt": core.now_ms() - 86400000, "dayId": days[0]["id"],
                          "dayName": days[0]["name"], "exercises": []})
    up = core.upcoming_workouts(st)
    assert [u["day"]["name"] for u in up] == ["Alt A", "Üst B", "Alt B", "Üst A"]
    assert len(core.upcoming_workouts(st, count=2)) == 2
    assert core.upcoming_workouts(core.default_state()) == []


def test_upcoming_workouts_repeats_days_when_week_longer_than_program():
    st = core.default_state()
    core.create_program(st, "P", "strength", "full", 2)
    up = core.upcoming_workouts(st, count=4)
    assert [u["repeat"] for u in up] == [False, False, True, True]
    assert all(e["depends"] for e in up[2]["exercises"])


def test_upcoming_workouts_suggestions_and_trends():
    st = _upc_state()
    now = core.now_ms()
    day = st["program"]["days"][0]
    bench = next(e for e in day["exercises"] if e["name"] == "Bench Press")
    tmax, tsets = bench["targetRepsMax"], bench["targetSets"]
    # Bench: iki antrenman tum setler tavanda -> artis
    for i in (3, 1):
        st["history"].append({"id": f"b{i}", "startedAt": now - i * 86400000, "dayId": day["id"],
                              "dayName": day["name"],
                              "exercises": [{"name": "Bench Press",
                                             "sets": [{"weight": 80, "reps": tmax}] * tsets}]})
    up = core.upcoming_workouts(st, now=now)
    # son yapilan Ust A -> Ust A sirada 4. olur
    ust_a = next(u for u in up if u["day"]["id"] == day["id"])
    b = next(e for e in ust_a["exercises"] if e["name"] == "Bench Press")
    assert b["trend"] == "up" and b["suggestion"]["weight"] > 80
    assert ust_a["up"] >= 1
    others = [e for e in ust_a["exercises"] if e["name"] != "Bench Press"]
    assert all(e["trend"] == "new" and e["suggestion"] is None for e in others)
    # hicbir sey kaydedilmez
    before = copy.deepcopy(st)
    core.upcoming_workouts(st, now=now)
    assert st == before
