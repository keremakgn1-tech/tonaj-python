"""
Tonaj - cekirdek veri modeli ve is mantigi.

Bu modul Kivy'ye BAGIMLI DEGIL - amac, arayuzden bagimsiz olarak duz Python ile
test edilebilmesi. main.py (Kivy arayuzu) bu modulu kullanir.
"""
import copy
import math
import itertools
import json
import os
import shutil
import threading
import uuid
import time
from datetime import datetime, timedelta

DAY_SECONDS = 24 * 3600

# ---------------------------------------------------------------------------
# Varsayilan hareket kutuphanesi + artis kategorisi + kas grubu
# ---------------------------------------------------------------------------
INCREMENT_CATEGORIES = {"compound": 2.5, "isolation": 1.25, "bodyweight": 0}

EXERCISE_INCREMENT = {
    "Ab Wheel Rollout": "bodyweight",
    "Arnold Press": "compound",
    "Assisted Dip Machine": "bodyweight",
    "Assisted Pull-up Machine": "bodyweight",
    "Barbell Calf Raise": "isolation",
    "Barbell Curl": "isolation",
    "Barbell Hip Thrust": "compound",
    "Barbell Lunge": "compound",
    "Barbell Overhead Press": "compound",
    "Barbell Pullover": "isolation",
    "Barbell Reverse Wrist Curl": "isolation",
    "Barbell Row": "compound",
    "Barbell Shrug": "isolation",
    "Barbell Skull Crusher": "isolation",
    "Barbell Step-Up": "compound",
    "Behind-the-Back Barbell Wrist Curl": "isolation",
    "Behind-the-Neck Press": "compound",
    "Belt Squat Machine": "compound",
    "Bench Dip": "bodyweight",
    "Bench Press": "compound",
    "Bicep Curl": "isolation",
    "Bird Dog": "bodyweight",
    "Bodyweight Step-Up": "bodyweight",
    "Bulgarian Split Squat": "compound",
    "Cable Bayesian Curl": "isolation",
    "Cable Crossover": "isolation",
    "Cable Crunch": "isolation",
    "Cable Curl": "isolation",
    "Cable Fly": "isolation",
    "Cable Front Raise": "isolation",
    "Cable Hip Abduction": "isolation",
    "Cable Kickback": "isolation",
    "Cable Lateral Raise": "isolation",
    "Cable Leg Curl": "isolation",
    "Cable Overhead Extension": "isolation",
    "Cable Overhead Rope Extension": "isolation",
    "Cable Pallof Press": "isolation",
    "Cable Pull-Through": "compound",
    "Cable Pullover": "isolation",
    "Cable Rear Delt Fly": "isolation",
    "Cable Rope Hammer Curl": "isolation",
    "Cable Row": "compound",
    "Cable Shrug": "isolation",
    "Cable Upright Row": "isolation",
    "Cable Woodchopper": "isolation",
    "Cable Wrist Curl": "isolation",
    "Calf Raise": "isolation",
    "Captain's Chair Leg Raise": "bodyweight",
    "Chest Dip": "bodyweight",
    "Chest Press Machine": "compound",
    "Chest-Supported Dumbbell Row": "compound",
    "Chin-up": "bodyweight",
    "Close-Grip Bench Press": "compound",
    "Close-Grip Lat Pulldown": "compound",
    "Concentration Curl": "isolation",
    "Cross-Body Hammer Curl": "isolation",
    "Crunch Machine": "isolation",
    "Dead Bug": "bodyweight",
    "Dead Hang": "bodyweight",
    "Deadlift": "compound",
    "Decline Bench Press": "compound",
    "Decline Cable Fly": "isolation",
    "Decline Dumbbell Fly": "isolation",
    "Decline Dumbbell Press": "compound",
    "Decline Push-up": "bodyweight",
    "Decline Sit-up": "bodyweight",
    "Decline Smith Machine Press": "compound",
    "Diamond Push-up": "bodyweight",
    "Dip": "bodyweight",
    "Donkey Calf Raise": "isolation",
    "Drag Curl": "isolation",
    "Dumbbell Calf Raise": "isolation",
    "Dumbbell Curl": "isolation",
    "Dumbbell Fly": "isolation",
    "Dumbbell Glute Bridge": "compound",
    "Dumbbell Hammer Curl": "isolation",
    "Dumbbell Lunge": "compound",
    "Dumbbell Preacher Curl": "isolation",
    "Dumbbell Pullover": "isolation",
    "Dumbbell Rear Delt Fly": "isolation",
    "Dumbbell Romanian Deadlift": "compound",
    "Dumbbell Shoulder Press": "compound",
    "Dumbbell Shrug": "isolation",
    "Dumbbell Side Bend": "isolation",
    "Dumbbell Skull Crusher": "isolation",
    "Dumbbell Step-Up": "compound",
    "Dumbbell Triceps Extension": "isolation",
    "Dumbbell Upright Row": "isolation",
    "Dumbbell Wrist Curl": "isolation",
    "EZ Barbell Curl": "isolation",
    "EZ-Bar Preacher Curl": "isolation",
    "Ez Bar Skull Crusher": "isolation",
    "Face Pull": "isolation",
    "Farmer's Walk": "compound",
    "Flat Dumbbell Press": "compound",
    "Floor Press (Barbell)": "compound",
    "Floor Press (Dumbbell)": "compound",
    "Front Raise": "isolation",
    "Front Squat": "compound",
    "Glute Bridge": "compound",
    "Glute Ham Raise": "bodyweight",
    "Glute Machine": "isolation",
    "Goblet Squat": "compound",
    "Good Morning": "compound",
    "Hack Squat Machine": "compound",
    "Hanging Knee Raise": "bodyweight",
    "Hanging Leg Raise": "bodyweight",
    "Hip Abduction Machine": "isolation",
    "Hip Adduction Machine": "isolation",
    "Hip Thrust": "compound",
    "Hyperextension": "bodyweight",
    "Incline Bench Press": "compound",
    "Incline Cable Fly": "isolation",
    "Incline Curl": "isolation",
    "Incline Dumbbell Curl": "isolation",
    "Incline Dumbbell Fly": "isolation",
    "Incline Dumbbell Press": "compound",
    "Incline Push-up": "bodyweight",
    "Incline Smith Machine Press": "compound",
    "Inverted Row": "bodyweight",
    "JM Press": "compound",
    "Kettlebell Farmer's Walk": "compound",
    "Landmine Press": "compound",
    "Lat Pulldown": "compound",
    "Lateral Raise (Dumbbell/Cable)": "isolation",
    "Leg Curl": "isolation",
    "Leg Extension": "isolation",
    "Leg Press": "compound",
    "Leg Press Calf Raise": "isolation",
    "Leg Raise": "bodyweight",
    "Lying Leg Curl Machine": "isolation",
    "Machine Ab Coaster": "isolation",
    "Machine Bicep Curl": "isolation",
    "Machine Crunch": "isolation",
    "Machine Decline Chest Press": "compound",
    "Machine Glute Kickback": "isolation",
    "Machine High Row": "compound",
    "Machine Hip Thrust": "compound",
    "Machine Incline Chest Press": "compound",
    "Machine Lateral Raise": "isolation",
    "Machine Leg Extension": "isolation",
    "Machine Low Row": "compound",
    "Machine Preacher Curl": "isolation",
    "Machine Rear Delt Fly": "isolation",
    "Machine Row (Chest-Supported)": "compound",
    "Machine Shoulder Press": "compound",
    "Machine Shrug": "isolation",
    "Machine Triceps Extension": "isolation",
    "Meadows Row": "compound",
    "Nordic Curl": "bodyweight",
    "Overhead Press": "compound",
    "Overhead Triceps Extension": "isolation",
    "Pec Deck (Chest Fly Machine)": "isolation",
    "Pendlay Row": "compound",
    "Pendulum Squat Machine": "compound",
    "Plank": "bodyweight",
    "Plate Front Raise": "isolation",
    "Plate Pinch Hold": "isolation",
    "Preacher Curl": "isolation",
    "Pull-up": "bodyweight",
    "Push Press": "compound",
    "Push-up": "bodyweight",
    "Rack Pull": "compound",
    "Reverse Barbell Curl": "isolation",
    "Reverse Pec Deck": "isolation",
    "Reverse Wrist Curl": "isolation",
    "Reverse-Grip Lat Pulldown": "compound",
    "Romanian Deadlift (RDL)": "compound",
    "Rope Pushdown": "isolation",
    "Russian Twist": "bodyweight",
    "Seated Barbell Shoulder Press": "compound",
    "Seated Cable Row": "compound",
    "Seated Calf Raise": "isolation",
    "Seated Dumbbell Shoulder Press": "compound",
    "Seated Leg Curl Machine": "isolation",
    "Shoulder Press (Dumbbell)": "compound",
    "Side Plank": "bodyweight",
    "Single-Arm Cable Chest Press": "isolation",
    "Single-Arm Cable Pushdown": "isolation",
    "Single-Arm Dumbbell Row": "compound",
    "Single-Arm Lat Pulldown": "compound",
    "Single-Leg Calf Raise": "bodyweight",
    "Single-Leg Leg Press": "compound",
    "Single-Leg Romanian Deadlift": "compound",
    "Sissy Squat": "bodyweight",
    "Sissy Squat Machine": "isolation",
    "Sit-up": "bodyweight",
    "Smith Machine Bench Press": "compound",
    "Smith Machine Calf Raise": "isolation",
    "Smith Machine Hip Thrust": "compound",
    "Smith Machine Romanian Deadlift": "compound",
    "Smith Machine Row": "compound",
    "Smith Machine Shoulder Press": "compound",
    "Smith Machine Shrug": "isolation",
    "Smith Machine Squat": "compound",
    "Spider Curl": "isolation",
    "Squat": "compound",
    "Standing Calf Raise Machine": "isolation",
    "Standing Leg Curl Machine": "isolation",
    "Stiff-Leg Deadlift": "compound",
    "Straight Arm Pulldown": "isolation",
    "Sumo Deadlift": "compound",
    "Svend Press": "isolation",
    "T-Bar Row": "compound",
    "Triceps Dip Machine": "compound",
    "Triceps Kickback": "isolation",
    "Triceps Pushdown": "isolation",
    "Upright Row": "isolation",
    "V-Bar Pushdown": "isolation",
    "V-Squat Machine": "compound",
    "Vertical Leg Press": "compound",
    "Walking Lunge": "compound",
    "Weighted Cable Crunch (Kneeling)": "isolation",
    "Wide-Grip Lat Pulldown": "compound",
    "Wrist Curl": "isolation",
    "Zercher Squat": "compound",
    "Zottman Curl": "isolation",
}
DEFAULT_EXERCISES = sorted(EXERCISE_INCREMENT.keys())

MUSCLE_GROUPS = ["Göğüs", "Sırt", "Omuz", "Biceps", "Triceps", "Quadriceps", "Hamstring", "Glute", "Baldır", "Core", "Ön Kol", "Trapez"]
MUSCLE_GROUP_DEFAULTS = {
    "Ab Wheel Rollout": ["Core"],
    "Arnold Press": ["Omuz", "Triceps"],
    "Assisted Dip Machine": ["Göğüs", "Triceps"],
    "Assisted Pull-up Machine": ["Sırt", "Biceps"],
    "Barbell Calf Raise": ["Baldır"],
    "Barbell Curl": ["Biceps"],
    "Barbell Hip Thrust": ["Glute", "Hamstring"],
    "Barbell Lunge": ["Quadriceps", "Glute"],
    "Barbell Overhead Press": ["Omuz", "Triceps"],
    "Barbell Pullover": ["Sırt", "Göğüs"],
    "Barbell Reverse Wrist Curl": ["Ön Kol"],
    "Barbell Row": ["Sırt", "Biceps"],
    "Barbell Shrug": ["Trapez"],
    "Barbell Skull Crusher": ["Triceps"],
    "Barbell Step-Up": ["Quadriceps", "Glute"],
    "Behind-the-Back Barbell Wrist Curl": ["Ön Kol"],
    "Behind-the-Neck Press": ["Omuz", "Triceps"],
    "Belt Squat Machine": ["Quadriceps", "Glute"],
    "Bench Dip": ["Triceps"],
    "Bench Press": ["Göğüs", "Triceps"],
    "Bicep Curl": ["Biceps"],
    "Bird Dog": ["Core"],
    "Bodyweight Step-Up": ["Glute", "Quadriceps"],
    "Bulgarian Split Squat": ["Quadriceps", "Glute"],
    "Cable Bayesian Curl": ["Biceps"],
    "Cable Crossover": ["Göğüs"],
    "Cable Crunch": ["Core"],
    "Cable Curl": ["Biceps"],
    "Cable Fly": ["Göğüs"],
    "Cable Front Raise": ["Omuz"],
    "Cable Hip Abduction": ["Glute"],
    "Cable Kickback": ["Glute"],
    "Cable Lateral Raise": ["Omuz"],
    "Cable Leg Curl": ["Hamstring"],
    "Cable Overhead Extension": ["Triceps"],
    "Cable Overhead Rope Extension": ["Triceps"],
    "Cable Pallof Press": ["Core"],
    "Cable Pull-Through": ["Glute", "Hamstring"],
    "Cable Pullover": ["Sırt"],
    "Cable Rear Delt Fly": ["Omuz", "Sırt"],
    "Cable Rope Hammer Curl": ["Biceps", "Ön Kol"],
    "Cable Row": ["Sırt"],
    "Cable Shrug": ["Trapez"],
    "Cable Upright Row": ["Omuz", "Trapez"],
    "Cable Woodchopper": ["Core"],
    "Cable Wrist Curl": ["Ön Kol"],
    "Calf Raise": ["Baldır"],
    "Captain's Chair Leg Raise": ["Core"],
    "Chest Dip": ["Göğüs", "Triceps"],
    "Chest Press Machine": ["Göğüs", "Triceps"],
    "Chest-Supported Dumbbell Row": ["Sırt"],
    "Chin-up": ["Sırt", "Biceps"],
    "Close-Grip Bench Press": ["Triceps", "Göğüs"],
    "Close-Grip Lat Pulldown": ["Sırt", "Biceps"],
    "Concentration Curl": ["Biceps"],
    "Cross-Body Hammer Curl": ["Biceps", "Ön Kol"],
    "Crunch Machine": ["Core"],
    "Dead Bug": ["Core"],
    "Dead Hang": ["Ön Kol", "Sırt"],
    "Deadlift": ["Sırt", "Hamstring", "Glute"],
    "Decline Bench Press": ["Göğüs", "Triceps"],
    "Decline Cable Fly": ["Göğüs"],
    "Decline Dumbbell Fly": ["Göğüs"],
    "Decline Dumbbell Press": ["Göğüs", "Triceps"],
    "Decline Push-up": ["Göğüs", "Triceps"],
    "Decline Sit-up": ["Core"],
    "Decline Smith Machine Press": ["Göğüs", "Triceps"],
    "Diamond Push-up": ["Triceps", "Göğüs"],
    "Dip": ["Triceps", "Göğüs"],
    "Donkey Calf Raise": ["Baldır"],
    "Drag Curl": ["Biceps"],
    "Dumbbell Calf Raise": ["Baldır"],
    "Dumbbell Curl": ["Biceps"],
    "Dumbbell Fly": ["Göğüs"],
    "Dumbbell Glute Bridge": ["Glute", "Hamstring"],
    "Dumbbell Hammer Curl": ["Biceps", "Ön Kol"],
    "Dumbbell Lunge": ["Quadriceps", "Glute"],
    "Dumbbell Preacher Curl": ["Biceps"],
    "Dumbbell Pullover": ["Sırt", "Göğüs"],
    "Dumbbell Rear Delt Fly": ["Omuz", "Sırt"],
    "Dumbbell Romanian Deadlift": ["Hamstring", "Glute"],
    "Dumbbell Shoulder Press": ["Omuz", "Triceps"],
    "Dumbbell Shrug": ["Trapez"],
    "Dumbbell Side Bend": ["Core"],
    "Dumbbell Skull Crusher": ["Triceps"],
    "Dumbbell Step-Up": ["Quadriceps", "Glute"],
    "Dumbbell Triceps Extension": ["Triceps"],
    "Dumbbell Upright Row": ["Omuz", "Trapez"],
    "Dumbbell Wrist Curl": ["Ön Kol"],
    "EZ Barbell Curl": ["Biceps"],
    "EZ-Bar Preacher Curl": ["Biceps"],
    "Ez Bar Skull Crusher": ["Triceps"],
    "Face Pull": ["Omuz", "Sırt"],
    "Farmer's Walk": ["Ön Kol", "Trapez"],
    "Flat Dumbbell Press": ["Göğüs", "Triceps"],
    "Floor Press (Barbell)": ["Göğüs", "Triceps"],
    "Floor Press (Dumbbell)": ["Göğüs", "Triceps"],
    "Front Raise": ["Omuz"],
    "Front Squat": ["Quadriceps", "Glute"],
    "Glute Bridge": ["Glute", "Hamstring"],
    "Glute Ham Raise": ["Hamstring", "Glute"],
    "Glute Machine": ["Glute"],
    "Goblet Squat": ["Quadriceps", "Glute"],
    "Good Morning": ["Hamstring", "Glute"],
    "Hack Squat Machine": ["Quadriceps"],
    "Hanging Knee Raise": ["Core"],
    "Hanging Leg Raise": ["Core"],
    "Hip Abduction Machine": ["Glute"],
    "Hip Adduction Machine": ["Glute"],
    "Hip Thrust": ["Glute", "Hamstring"],
    "Hyperextension": ["Hamstring", "Glute"],
    "Incline Bench Press": ["Göğüs", "Omuz"],
    "Incline Cable Fly": ["Göğüs"],
    "Incline Curl": ["Biceps"],
    "Incline Dumbbell Curl": ["Biceps"],
    "Incline Dumbbell Fly": ["Göğüs"],
    "Incline Dumbbell Press": ["Göğüs", "Omuz"],
    "Incline Push-up": ["Göğüs", "Omuz"],
    "Incline Smith Machine Press": ["Göğüs", "Omuz"],
    "Inverted Row": ["Sırt", "Biceps"],
    "JM Press": ["Triceps", "Göğüs"],
    "Kettlebell Farmer's Walk": ["Ön Kol", "Trapez"],
    "Landmine Press": ["Göğüs", "Omuz"],
    "Lat Pulldown": ["Sırt"],
    "Lateral Raise (Dumbbell/Cable)": ["Omuz"],
    "Leg Curl": ["Hamstring"],
    "Leg Extension": ["Quadriceps"],
    "Leg Press": ["Quadriceps", "Glute"],
    "Leg Press Calf Raise": ["Baldır"],
    "Leg Raise": ["Core"],
    "Lying Leg Curl Machine": ["Hamstring"],
    "Machine Ab Coaster": ["Core"],
    "Machine Bicep Curl": ["Biceps"],
    "Machine Crunch": ["Core"],
    "Machine Decline Chest Press": ["Göğüs", "Triceps"],
    "Machine Glute Kickback": ["Glute"],
    "Machine High Row": ["Sırt"],
    "Machine Hip Thrust": ["Glute", "Hamstring"],
    "Machine Incline Chest Press": ["Göğüs", "Omuz"],
    "Machine Lateral Raise": ["Omuz"],
    "Machine Leg Extension": ["Quadriceps"],
    "Machine Low Row": ["Sırt"],
    "Machine Preacher Curl": ["Biceps"],
    "Machine Rear Delt Fly": ["Omuz", "Sırt"],
    "Machine Row (Chest-Supported)": ["Sırt"],
    "Machine Shoulder Press": ["Omuz", "Triceps"],
    "Machine Shrug": ["Trapez"],
    "Machine Triceps Extension": ["Triceps"],
    "Meadows Row": ["Sırt"],
    "Nordic Curl": ["Hamstring"],
    "Overhead Press": ["Omuz", "Triceps"],
    "Overhead Triceps Extension": ["Triceps"],
    "Pec Deck (Chest Fly Machine)": ["Göğüs"],
    "Pendlay Row": ["Sırt", "Biceps"],
    "Pendulum Squat Machine": ["Quadriceps", "Glute"],
    "Plank": ["Core"],
    "Plate Front Raise": ["Omuz"],
    "Plate Pinch Hold": ["Ön Kol"],
    "Preacher Curl": ["Biceps"],
    "Pull-up": ["Sırt", "Biceps"],
    "Push Press": ["Omuz", "Triceps"],
    "Push-up": ["Göğüs", "Triceps"],
    "Rack Pull": ["Sırt", "Hamstring"],
    "Reverse Barbell Curl": ["Ön Kol", "Biceps"],
    "Reverse Pec Deck": ["Omuz", "Sırt"],
    "Reverse Wrist Curl": ["Ön Kol"],
    "Reverse-Grip Lat Pulldown": ["Sırt", "Biceps"],
    "Romanian Deadlift (RDL)": ["Hamstring", "Glute"],
    "Rope Pushdown": ["Triceps"],
    "Russian Twist": ["Core"],
    "Seated Barbell Shoulder Press": ["Omuz", "Triceps"],
    "Seated Cable Row": ["Sırt", "Biceps"],
    "Seated Calf Raise": ["Baldır"],
    "Seated Dumbbell Shoulder Press": ["Omuz", "Triceps"],
    "Seated Leg Curl Machine": ["Hamstring"],
    "Shoulder Press (Dumbbell)": ["Omuz", "Triceps"],
    "Side Plank": ["Core"],
    "Single-Arm Cable Chest Press": ["Göğüs"],
    "Single-Arm Cable Pushdown": ["Triceps"],
    "Single-Arm Dumbbell Row": ["Sırt", "Biceps"],
    "Single-Arm Lat Pulldown": ["Sırt"],
    "Single-Leg Calf Raise": ["Baldır"],
    "Single-Leg Leg Press": ["Quadriceps", "Glute"],
    "Single-Leg Romanian Deadlift": ["Hamstring", "Glute"],
    "Sissy Squat": ["Quadriceps"],
    "Sissy Squat Machine": ["Quadriceps"],
    "Sit-up": ["Core"],
    "Smith Machine Bench Press": ["Göğüs", "Triceps"],
    "Smith Machine Calf Raise": ["Baldır"],
    "Smith Machine Hip Thrust": ["Glute", "Hamstring"],
    "Smith Machine Romanian Deadlift": ["Hamstring", "Glute"],
    "Smith Machine Row": ["Sırt"],
    "Smith Machine Shoulder Press": ["Omuz", "Triceps"],
    "Smith Machine Shrug": ["Trapez"],
    "Smith Machine Squat": ["Quadriceps", "Glute"],
    "Spider Curl": ["Biceps"],
    "Squat": ["Quadriceps", "Glute"],
    "Standing Calf Raise Machine": ["Baldır"],
    "Standing Leg Curl Machine": ["Hamstring"],
    "Stiff-Leg Deadlift": ["Hamstring", "Glute"],
    "Straight Arm Pulldown": ["Sırt"],
    "Sumo Deadlift": ["Sırt", "Hamstring", "Glute"],
    "Svend Press": ["Göğüs"],
    "T-Bar Row": ["Sırt", "Biceps"],
    "Triceps Dip Machine": ["Triceps", "Göğüs"],
    "Triceps Kickback": ["Triceps"],
    "Triceps Pushdown": ["Triceps"],
    "Upright Row": ["Omuz", "Trapez"],
    "V-Bar Pushdown": ["Triceps"],
    "V-Squat Machine": ["Quadriceps", "Glute"],
    "Vertical Leg Press": ["Quadriceps", "Glute"],
    "Walking Lunge": ["Quadriceps", "Glute"],
    "Weighted Cable Crunch (Kneeling)": ["Core"],
    "Wide-Grip Lat Pulldown": ["Sırt"],
    "Wrist Curl": ["Ön Kol"],
    "Zercher Squat": ["Quadriceps", "Glute"],
    "Zottman Curl": ["Biceps", "Ön Kol"],
}


def increment_category_for(name, state=None):
    """Hareketin artis kategorisi: once kullanicinin yeniden adlandirmayla
    tasidigi (state["incrementOverrides"]) deger, sonra sabit tablo, yoksa
    "compound"."""
    if state is not None:
        cat = (state.get("incrementOverrides") or {}).get(name)
        if cat in INCREMENT_CATEGORIES:
            return cat
    return EXERCISE_INCREMENT.get(name, "compound")


INCREMENT_STEP_CHOICES_KG = (1.25, 2.5, 5.0, 10.0)
MAX_INCREMENT_STEP_KG = 50.0


def custom_increment_step(name, state):
    """Kullanicinin bu hareket icin (makineye gore) sectigi artis adimi (kg);
    secilmemis ya da gecersizse None."""
    if state is None:
        return None
    v = _num((state.get("incrementSteps") or {}).get(name))
    if v is not None and MIN_INCREMENT_STEP_KG <= v <= MAX_INCREMENT_STEP_KG:
        return v
    return None


DEFAULT_INCREMENT_KG = 2.5
MIN_INCREMENT_STEP_KG = 0.25


def default_increment_kg(state):
    """Aktif programin varsayilan artis adimi (kg); program kural icermiyorsa
    Ayarlar'daki eski deger."""
    prog_rules = ((state or {}).get("program") or {}).get("rules")
    if isinstance(prog_rules, dict) and _num(prog_rules.get("defaultIncrementKg")) is not None:
        v = _num(prog_rules.get("defaultIncrementKg"))
        if MIN_INCREMENT_STEP_KG <= v <= MAX_INCREMENT_STEP_KG:
            return v
    v = _num(((state or {}).get("settings") or {}).get("defaultIncrementKg"))
    if v is not None and MIN_INCREMENT_STEP_KG <= v <= MAX_INCREMENT_STEP_KG:
        return v
    return DEFAULT_INCREMENT_KG


def default_increment_for(name, state=None):
    """Hareket icin OZEL adim secilmediginde kullanilan adim: vucut agirligi
    hareketleri 0 (tekrar artirilir), digerleri genel varsayilan adim. state
    verilmezse (eski cagrilar) hareket turune gore eski sabit deger."""
    cat = INCREMENT_CATEGORIES[increment_category_for(name, state)]
    if cat == 0 or state is None:
        return cat
    return default_increment_kg(state)


def increment_for(name, state=None):
    """Hareketin agirlik artis adimi (kg): once kullanicinin bu hareket icin
    sectigi adim (state["incrementSteps"]), yoksa genel varsayilan adim."""
    custom = custom_increment_step(name, state)
    if custom is not None:
        return custom
    return default_increment_for(name, state)


def set_increment_step(state, name, step_kg):
    """Hareket icin artis adimini ayarlar (None = varsayilana don). Gecersiz
    deger ValueError, hicbir sey degismez."""
    steps = state.setdefault("incrementSteps", {})
    if step_kg is None:
        steps.pop(name, None)
        return
    v = _num(step_kg)
    if v is None or not (MIN_INCREMENT_STEP_KG <= v <= MAX_INCREMENT_STEP_KG):
        raise ValueError("gecersiz artis adimi")
    steps[name] = round(v, 4)


def clean_name(name):
    """Hareket adini normallestirir: bas/son bosluklari atar, ic bosluklari
    teke indirir ("Squat " ve "Squat  Press" gibi gorunmez farklar olmasin)."""
    return " ".join(str(name or "").split())


def uid():
    return uuid.uuid4().hex[:10]


def now_ms():
    return int(time.time() * 1000)


# ---------------------------------------------------------------------------
# Baslangic (seed) programi
# ---------------------------------------------------------------------------
def build_seed_program():
    def ex(name, sets, rmin, rmax, weight, rir, rest):
        return {"name": name, "targetSets": sets, "targetRepsMin": rmin, "targetRepsMax": rmax,
                "targetWeight": weight, "targetRIR": rir, "restSeconds": rest}

    return {"days": [
        {"id": uid(), "name": "1. Gün: İtiş (Göğüs-Omuz-Triceps)", "exercises": [
            ex("Bench Press", 3, 6, 8, None, 2, 150),
            ex("Incline Dumbbell Press", 3, 8, 10, None, 2, 120),
            ex("Lateral Raise (Dumbbell/Cable)", 4, 12, 15, None, 1, 60),
            ex("Face Pull", 3, 12, 15, None, 1, 60),
            ex("Ez Bar Skull Crusher", 3, 10, 12, None, 1, 90),
            ex("Triceps Pushdown", 3, 10, 12, None, 1, 90),
        ]},
        {"id": uid(), "name": "2. Gün: Çekiş (Sırt-Omuz-Biceps-Ön Kol)", "exercises": [
            ex("Lat Pulldown", 3, 8, 10, None, 2, 120),
            ex("Cable Row", 3, 8, 10, None, 2, 120),
            ex("Reverse Pec Deck", 3, 12, 15, None, 1, 60),
            ex("Bulgarian Split Squat", 3, 8, 10, None, 2, 90),
            ex("Preacher Curl", 3, 10, 12, None, 1, 75),
            ex("Dumbbell Hammer Curl", 3, 10, 12, None, 1, 75),
        ]},
        {"id": uid(), "name": "3. Gün: Bacak & Karın", "exercises": [
            ex("Hack Squat Machine", 3, 8, 10, None, 2, 150),
            ex("Romanian Deadlift (RDL)", 3, 8, 10, None, 2, 150),
            ex("Hip Thrust", 3, 8, 10, None, 2, 120),
            ex("Leg Extension", 3, 12, 15, None, 1, 75),
            ex("Leg Curl", 3, 10, 12, None, 1, 75),
            ex("Calf Raise", 3, 12, 15, None, 1, 60),
            ex("Hanging Leg Raise", 3, 12, 15, None, 1, 60),
            ex("Cable Pallof Press", 2, 10, 12, None, 1, 60),
        ]},
    ]}


def default_state():
    return {
        "activeSession": None,
        "history": [],
        "library": [],
        "program": {"days": [], "goal": DEFAULT_GOAL},
        "programLibrary": [],
        "muscleGroups": {},
        "incrementOverrides": {},
        "incrementSteps": {},
        "hiddenDefaults": [],
        "bodyweightLog": [],
        "settings": {"lastBackupAt": None, "weightUnit": "kg", "fontScale": 1.0,
                     "restSeconds": DEFAULT_REST_SECONDS,
                     "progressionSessions": 2,
                     "defaultIncrementKg": DEFAULT_INCREMENT_KG,
                     "askFeel": True},
    }


def validate_state_schema(data):
    """Bir state dict'inin (diskten okunan ya da ice aktarilan bir yedek)
    ic yapisinin calisir durumdaki koda uygun olup olmadigini kontrol eder.
    Uygun degilse aciklayici bir ValueError firlatir, uygunsa sessizce doner.

    KOK NEDEN (kod incelemesinde bulundu - "ice aktarilan yedek yuzeysel
    dogrulaniyor"): import_backup() ONCEDEN sadece 4 ust-seviye anahtarin
    ("history", "program", "library", "activeSession") VAR OLUP OLMADIGINA
    bakiyordu - ic yapiyi (orn. her set'te weight/reps alanlarinin sayisal
    olmasi) hic dogrulamiyordu. Bozuk/elle duzenlenmis bir yedek dosyasi
    boylece "gecerli" kabul edilip app.state'e atanabiliyor, sonrasinda
    session_tonnage/suggested_weight_for gibi fonksiyonlar KeyError/TypeError
    ile ANLASILMAZ bir sekilde cokebiliyordu (kullaniciya "bu yedek bozuk"
    yerine alakasiz bir hata/cokme gorunuyordu).

    Bu fonksiyon "paranoyak bir sema motoru" degil - amac, en azindan asagi
    akista cokmeye yol acacak en kritik tip hatalarini (liste yerine obje,
    sayi yerine string vb.) BURADA, net bir Turkce mesajla yakalamak.
    """
    if not isinstance(data, dict):
        raise ValueError(f"beklenen bir obje (dict), gelen: {type(data).__name__}")

    required = ("history", "program", "library", "activeSession")
    missing = [k for k in required if k not in data]
    if missing:
        raise ValueError(f"eksik alan: {', '.join(missing)}")

    if not isinstance(data["history"], list):
        raise ValueError("'history' bir liste olmalı")
    if not isinstance(data["program"], dict) or not isinstance(data["program"].get("days"), list):
        raise ValueError("'program.days' bir liste olmalı")
    if not isinstance(data["library"], list):
        raise ValueError("'library' bir liste olmalı")
    if data["activeSession"] is not None and not isinstance(data["activeSession"], dict):
        raise ValueError("'activeSession' null ya da obje olmalı")

    # Task 21 (yazi tipi boyutu ayari) - "settings" zorunlu bir alan degil
    # (eski yedeklerde hic olmayabilir, bkz. yukaridaki "required" listesi),
    # ama VARSA ve icinde fontScale VARSA gecerli/makul bir sayi olmali;
    # yoksa elle bozulmus/eski bir yedek sp_() icinde sessizce garip bir
    # yazi boyutuna ya da TypeError'a yol acardi.
    settings = data.get("settings")
    if settings is not None:
        if not isinstance(settings, dict):
            raise ValueError("'settings' bir obje olmalı")
        font_scale = settings.get("fontScale")
        if font_scale is not None:
            if not isinstance(font_scale, (int, float)) or isinstance(font_scale, bool):
                raise ValueError("'settings.fontScale' sayısal olmalı")
            if not (0.5 <= font_scale <= 2.0):
                raise ValueError("'settings.fontScale' 0.5 ile 2.0 arasında olmalı")

    def check_sets(sets, where):
        if not isinstance(sets, list):
            raise ValueError(f"{where}: 'sets' bir liste olmalı")
        for s in sets:
            if not isinstance(s, dict):
                raise ValueError(f"{where}: her set bir obje olmalı")
            for field in ("weight", "reps"):
                v = s.get(field)
                if v is not None and not isinstance(v, (int, float)):
                    raise ValueError(f"{where}: set '{field}' değeri sayısal olmalı")

    def check_exercises(exercises, where):
        if not isinstance(exercises, list):
            raise ValueError(f"{where}: 'exercises' bir liste olmalı")
        for ex in exercises:
            if not isinstance(ex, dict):
                raise ValueError(f"{where}: her hareket bir obje olmalı")
            check_sets(ex.get("sets", []), f"{where}/{ex.get('name', '?')}")

    for i, sess in enumerate(data["history"]):
        if not isinstance(sess, dict):
            raise ValueError(f"history[{i}]: bir obje olmalı")
        check_exercises(sess.get("exercises", []), f"history[{i}]")

    if data["activeSession"] is not None:
        check_exercises(data["activeSession"].get("exercises", []), "activeSession")


def _num(v):
    """Sayisal degeri float'a cevirir; cevrilemezse None."""
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        try:
            return float(v.replace(",", "."))
        except ValueError:
            return None
    return None


def _sanitize_sets(sets):
    out = []
    if not isinstance(sets, list):
        return out
    for st in sets:
        if not isinstance(st, dict):
            continue
        reps = _num(st.get("reps"))
        if reps is None or reps < 0:
            continue  # tekrari olmayan set anlamsiz - at
        weight = _num(st.get("weight"))
        st = dict(st)
        st["weight"] = weight if (weight is not None and weight >= 0) else 0.0
        st["reps"] = int(reps)
        out.append(st)
    return out


def _sanitize_exercises(exs):
    out = []
    if not isinstance(exs, list):
        return out
    for ex in exs:
        if not isinstance(ex, dict):
            continue
        name = clean_name(ex.get("name"))
        if not name:
            continue
        ex = dict(ex)
        ex["name"] = name
        ex["sets"] = _sanitize_sets(ex.get("sets", []))
        out.append(ex)
    return out


def _sanitize_session(sess):
    sess = dict(sess)
    if not sess.get("id"):
        sess["id"] = uid()
    started = _num(sess.get("startedAt"))
    sess["startedAt"] = int(started) if started is not None else 0
    sess["exercises"] = _sanitize_exercises(sess.get("exercises", []))
    if sess.get("feel") not in FEELS:
        sess.pop("feel", None)
    return sess


def _sanitize_program(prog, settings):
    """Program profilini onarir. Eski tek-program verisini GOC ettirir: kimlik,
    ad ("Programim"), bolunme ("custom"), haftalik gun sayisi ve ilerleme
    kurallari (eskiden Ayarlar'daydi) eksikse eklenir. Gunler/hareketler aynen."""
    prog = dict(prog)
    if prog.get("goal") not in GOALS:
        prog["goal"] = DEFAULT_GOAL
    if isinstance(prog.get("days"), list):
        days = []
        for d in prog["days"]:
            if not isinstance(d, dict):
                continue
            d = dict(d)
            d.setdefault("id", uid())
            d.setdefault("name", "Gün")
            d["exercises"] = [
                dict(e, name=clean_name(e.get("name")))
                for e in d.get("exercises", []) if isinstance(e, dict) and clean_name(e.get("name"))
            ] if isinstance(d.get("exercises"), list) else []
            days.append(d)
        prog["days"] = days
    else:
        prog["days"] = []
    prog.setdefault("id", uid())
    if not isinstance(prog.get("name"), str) or not prog["name"].strip():
        prog["name"] = "Programım"
    if prog.get("split") not in SPLITS:
        prog["split"] = "custom"
    dpw = _num(prog.get("daysPerWeek"))
    prog["daysPerWeek"] = int(min(7, max(1, dpw))) if dpw is not None else max(1, min(7, len(prog["days"]) or 3))
    rules = prog.get("rules") if isinstance(prog.get("rules"), dict) else {}
    settings = settings or {}
    prog["rules"] = _clean_rules({
        "progressionSessions": rules.get("progressionSessions", settings.get("progressionSessions")),
        "defaultIncrementKg": rules.get("defaultIncrementKg", settings.get("defaultIncrementKg")),
        "deloadWeeks": rules.get("deloadWeeks"),
    }, prog["goal"])
    return prog


def sanitize_state(data):
    """Diskten okunan ya da ice aktarilan bir state'i ONARIR: eksik
    anahtarlari varsayilanlarla doldurur, kucuk tip/aralik hatalarini
    (bos agirlik, gecersiz yazi boyutu, adsiz hareket, eksik startedAt vb.)
    veriyi ATMADAN duzeltir. Yapisal olarak kurtarilamaz durumlar (history
    liste degil vb.) icin ValueError birakir - onu validate_state_schema()
    yakalar. Girdiyi DEGISTIRMEZ, yeni bir dict dondurur.

    KOK NEDEN: eskiden tek bir alandaki kucuk hata (orn. fontScale=3 ya da
    weight=null) tum dosyanin "bozuk" sayilip kenara alinmasina, ya da import
    edilen eksik bir yedegin sonradan KeyError ile cokmesine yol aciyordu.
    """
    if not isinstance(data, dict):
        raise ValueError(f"beklenen bir obje (dict), gelen: {type(data).__name__}")
    st = default_state()
    for k, v in data.items():
        st[k] = copy.deepcopy(v)

    base_settings = default_state()["settings"]
    raw_settings = data.get("settings")
    settings = dict(base_settings)
    if isinstance(raw_settings, dict):
        settings.update(copy.deepcopy(raw_settings))
    fs = _num(settings.get("fontScale"))
    settings["fontScale"] = fs if (fs is not None and 0.5 <= fs <= 2.0) else 1.0
    if settings.get("weightUnit") not in ("kg", "lb"):
        settings["weightUnit"] = "kg"
    settings["restSeconds"] = clamp_rest_seconds(settings.get("restSeconds"))
    settings["askFeel"] = settings.get("askFeel") is not False
    settings["defaultIncrementKg"] = default_increment_kg({"settings": settings})
    settings["progressionSessions"] = 1 if _num(settings.get("progressionSessions")) == 1 else 2
    st["settings"] = settings

    if not isinstance(st.get("muscleGroups"), dict) or not st["muscleGroups"]:
        st["muscleGroups"] = dict(MUSCLE_GROUP_DEFAULTS)
    if not isinstance(st.get("incrementOverrides"), dict):
        st["incrementOverrides"] = {}
    if not isinstance(st.get("incrementSteps"), dict):
        st["incrementSteps"] = {}
    st["incrementSteps"] = {k: v for k, v in st["incrementSteps"].items()
                            if isinstance(k, str) and custom_increment_step(k, st) is not None}
    if not isinstance(st.get("hiddenDefaults"), list):
        st["hiddenDefaults"] = []
    if not isinstance(st.get("bodyweightLog"), list):
        st["bodyweightLog"] = []

    if isinstance(st["history"], list):
        st["history"] = [_sanitize_session(s) for s in st["history"] if isinstance(s, dict)]
    if isinstance(st["library"], list):
        st["library"] = [clean_name(n) for n in st["library"] if clean_name(n)]
    prog = st.get("program")
    if isinstance(prog, dict):
        st["program"] = _sanitize_program(prog, settings)
    lib = st.get("programLibrary")
    st["programLibrary"] = [_sanitize_program(p, settings) for p in lib
                            if isinstance(p, dict)] if isinstance(lib, list) else []
    act = st.get("activeSession")
    if isinstance(act, dict):
        act = _sanitize_session(act)
        act.setdefault("dayName", None)
        act.setdefault("dayId", None)
        act["isDeload"] = bool(act.get("isDeload"))
        act.setdefault("note", "")
        st["activeSession"] = act
    return st


# ---------------------------------------------------------------------------
# Kalici depolama (JSON dosyasi)
# ---------------------------------------------------------------------------
# KOK NEDEN (detayli incelemede bulundu): main.py arka plan thread'inde, ayrica
# on_pause/on_stop'ta senkron OLARAK, ayni "<dosya>.tmp" yoluna yaziyordu.
# Yavas bir thread, on_pause'un yazdigi DAHA YENI veriyi eski veriyle
# ezebilir ya da iki yazim ayni gecici dosyada karisip bozuk JSON uretebilirdi.
# Ayrica fsync/yedek yoktu: pil/cokme aninda bos dosya kalabilirdi.
# DUZELTME: TEK kilit altinda yazim, her yazim icin benzersiz gecici dosya,
# fsync, yazmadan once onceki SAGLAM dosyanin ".bak" kopyasi ve sira numarasi
# (daha eski bir yukun daha yeniyi ezmesi engellenir).
_WRITE_LOCK = threading.Lock()
_SEQ = itertools.count(1)
_LAST_SEQ = {}
_SAVE_BLOCKED = set()


def next_write_seq():
    return next(_SEQ)


def write_json_atomic(path, payload, seq=None):
    """payload (hazir JSON metni) dosyaya guvenli yazar. Daha eski bir seq ile
    gelirse (daha yeni veri zaten yazilmis) yazmaz ve False doner."""
    d = os.path.dirname(path) or "."
    os.makedirs(d, exist_ok=True)
    with _WRITE_LOCK:
        if path in _SAVE_BLOCKED:
            raise OSError("kayit engellendi: mevcut dosya okunamadi/tasinamadi, uzerine yazilmiyor")
        if seq is not None and seq < _LAST_SEQ.get(path, 0):
            return False
        tmp = f"{path}.{os.getpid()}.{threading.get_ident()}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    ok = isinstance(json.load(f), dict)
                if ok:
                    shutil.copyfile(path, path + ".bak")
            except (OSError, ValueError):
                pass  # mevcut dosya zaten bozuk - .bak'taki iyi kopyayi koru
        os.replace(tmp, path)
        if seq is not None:
            _LAST_SEQ[path] = seq
    return True


def save_state(path, state):
    payload = json.dumps(state, ensure_ascii=False, indent=2)
    return write_json_atomic(path, payload, next_write_seq())


IMPORT_REQUIRED_KEYS = ("history", "program", "library", "activeSession")


def prepare_import(data):
    """Ice aktarilan bir yedegi (zaten json.loads edilmis) kullanima hazirlar:
    ONCE ham veride zorunlu anahtarlar aranir (yoksa rastgele bir JSON dosyasi
    secilip mevcut veri silinmesin), SONRA kucuk hatalar onarilir ve yapi
    dogrulanir. Gecersizse aciklayici ValueError."""
    if not isinstance(data, dict):
        raise ValueError(f"beklenen bir obje (dict), gelen: {type(data).__name__}")
    missing = [k for k in IMPORT_REQUIRED_KEYS if k not in data]
    if missing:
        raise ValueError(f"bu bir Tonaj yedeği değil, eksik alan: {', '.join(missing)}")
    state = sanitize_state(data)
    validate_state_schema(state)
    return state


def make_safety_copy(path, label, keep=3, state=None):
    """Geri alinamaz bir islemden (yedekten yukleme, tum veriyi sifirlama) ONCE
    mevcut verinin kopyasini '<dosya>.<label>-<zaman>.json' olarak saklar;
    ayni etiketten en yeni `keep` kopya tutulur. `state` verilirse (bellekteki
    EN GUNCEL veri - diske henuz yazilmamis olabilir) o yazilir, yoksa mevcut
    dosya kopyalanir. Kopya yolunu ya da basarisizsa None dondurur."""
    dst = f"{path}.{label}-{int(time.time())}.json"
    try:
        if state is not None:
            os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
            with open(dst, "w", encoding="utf-8") as f:
                json.dump(state, f, ensure_ascii=False, indent=2)
                f.flush()
                os.fsync(f.fileno())
        elif os.path.exists(path):
            shutil.copyfile(path, dst)
        else:
            return None
    except OSError:
        return None
    d = os.path.dirname(path) or "."
    prefix = os.path.basename(path) + "." + label + "-"
    old = sorted(f for f in os.listdir(d) if f.startswith(prefix))
    for f in old[:-keep]:
        try:
            os.remove(os.path.join(d, f))
        except OSError:
            pass
    return dst


def _read_state_file(path):
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    state = sanitize_state(data)
    validate_state_schema(state)
    return state


def _quarantine(path):
    """Okunamayan dosyayi silmeden yanina tasir. Tasinamazsa None doner."""
    corrupt_path = f"{path}.corrupt-{int(time.time())}"
    try:
        os.replace(path, corrupt_path)
        return corrupt_path
    except OSError:
        return None


def load_state(path):
    # DONUS DEGERI: (state, is_new, recovered_from_corruption)
    #
    # Sira: 1) ana dosya (sanitize_state ile kucuk hatalar ONARILIR), 2) ana
    # dosya JSON olarak bozuksa ".bak" (bir onceki saglam kayit), 3) ikisi de
    # olmazsa bozuk dosya ".corrupt-<zaman>" olarak KENARA ALINIR (silinmez) ve
    # bos state ile devam edilir. Dosya OKUNAMIYORSA (gecici OSError) ya da
    # kenara tasinamiyorsa uzerine ASLA yazilmaz (kayitlar bloklanir).
    def fresh():
        s = default_state()
        s["muscleGroups"] = dict(MUSCLE_GROUP_DEFAULTS)
        return s

    if os.path.exists(path):
        try:
            return _read_state_file(path), False, False
        except (OSError, ValueError, TypeError) as e:
            err = e
        bak = path + ".bak"
        if os.path.exists(bak):
            try:
                state = _read_state_file(bak)
                if _quarantine(path) is not None or not os.path.exists(path):
                    save_state(path, state)
                    print(f"[tonaj] UYARI: {path} okunamadi ({err!r}), .bak'tan geri yuklendi.")
                    return state, False, True
            except (OSError, ValueError, TypeError):
                pass
        corrupt_path = _quarantine(path)
        print(f"[tonaj] UYARI: {path} okunamadi ({err!r}), bozuk kopya "
              f"{corrupt_path} olarak birakildi, sifirdan basliyoruz.")
        state = fresh()
        if corrupt_path is None and os.path.exists(path):
            _SAVE_BLOCKED.add(path)  # orijinal dosyanin uzerine yazma
            return state, True, True
        save_state(path, state)
        return state, True, True
    # KULLANICI ISTEGI: yeni kurulumda ornek/varsayilan 3 gunluk program hic
    # OLUSTURULMASIN - program bos baslasin, gunleri kullanici kendi ekleyecek.
    state = fresh()
    save_state(path, state)
    return state, True, False


# ---------------------------------------------------------------------------
# Antrenman oturumu
# ---------------------------------------------------------------------------
def session_tonnage(session):
    total = 0.0
    for ex in session.get("exercises", []):
        for s in ex.get("sets", []):
            if not s.get("isWarmup"):
                total += s["weight"] * s["reps"]
    return total


DEFAULT_REST_SECONDS = 90
MIN_REST_SECONDS = 15
MAX_REST_SECONDS = 600


def clamp_rest_seconds(v):
    """Dinlenme suresini 15-600 sn araligina sabitler; gecersizse varsayilan (90)."""
    n = _num(v)
    if n is None:
        return DEFAULT_REST_SECONDS
    return int(min(MAX_REST_SECONDS, max(MIN_REST_SECONDS, round(n))))


def estimated_1rm(weight, reps):
    """Epley tahmini 1TM. 1 tekrar = agirligin kendisi; tekrar 12'de sinirlanir
    (cok yuksek tekrarlarda tahmin guvenilmez). 0 kg / gecersiz -> 0."""
    if not weight or weight <= 0 or not reps or reps < 1:
        return 0.0
    reps = min(int(reps), 12)
    return float(weight) if reps == 1 else float(weight) * (1 + reps / 30.0)


def best_e1rm_for(state, name):
    best = 0.0
    for s in state["history"]:
        for ex in s["exercises"]:
            if ex["name"] == name:
                for st in ex["sets"]:
                    if not st.get("isWarmup"):
                        best = max(best, estimated_1rm(st["weight"], st["reps"]))
    return best


def max_weight_for(state, name):
    best = 0.0
    for s in state["history"]:
        for ex in s["exercises"]:
            if ex["name"] == name:
                for st in ex["sets"]:
                    if not st.get("isWarmup"):
                        best = max(best, st["weight"])
    return best


def _history_newest_first(state):
    """Gecmisi EN YENI -> EN ESKI dondurur; listenin sirasina GUVENMEZ (ice
    aktarilan/elle duzenlenen yedeklerde sira bozuk olabilir). Esit
    zamanlarda mevcut sira korunur."""
    return sorted(state["history"], key=lambda s: s.get("startedAt", 0), reverse=True)


def history_for_exercise(state, name):
    pts = []
    for s in reversed(_history_newest_first(state)):  # oldest -> newest
        for ex in s["exercises"]:
            if ex["name"] == name:
                working = [st for st in ex["sets"] if not st.get("isWarmup")]
                if not working:
                    continue
                pts.append({"date": s["startedAt"], "max": max(st["weight"] for st in working)})
    return pts


PLATEAU_SESSIONS = 4
RECORD_WINDOW = 8
# Hareket icin tekrar araligi (Hedef) girilmemisse artis onerisi YINE de calissin
# diye hedef profilinin araligi kullanilir; oneri satiri bunu acikca belirtir.
DEFAULT_REP_MIN = 8
DEFAULT_REP_MAX = 12

# ---------------------------------------------------------------------------
# Hedef profili (Program ekranindan secilir): varsayilan tekrar araligi,
# "buyuk adim" icin tavanin kac tekrar ustune cikilmasi gerektigi ve onerilen
# dinlenme suresi.
# ---------------------------------------------------------------------------
GOALS = {
    "hypertrophy": {"label": "Hipertrofi", "rep_min": 8, "rep_max": 12, "overshoot": 3, "rest": 90},
    "strength": {"label": "Güç", "rep_min": 3, "rep_max": 6, "overshoot": 2, "rest": 180},
    "mixed": {"label": "Karma", "rep_min": 6, "rep_max": 10, "overshoot": 2, "rest": 120},
}
GOAL_ORDER = ("hypertrophy", "strength", "mixed")
DEFAULT_GOAL = "hypertrophy"

# Antrenman sonu tek dokunusluk geri bildirim ("Nasildi?")
FEELS = ("easy", "ok", "hard")

# Ara verme: bu kadar gun yapilmayan harekette kaldigin yerden degil hafif baslanir.
RETURN_GAP_DAYS = 14
RETURN_LONG_GAP_DAYS = 28
# Duraklama: ayni agirlikta son "yeni en iyi"den bu yana kac antrenman gecti.
STALL_WARN_SESSIONS = 2      # 3. antrenman: uyari
STALL_BACKOFF_SESSIONS = 3   # 4. antrenman: %10 geri cekilme onerisi
BACKOFF_FACTOR = 0.90
MAX_JUMP_FRACTION = 0.10     # tek seferde en fazla ~%10 (en az 1 adim)


def program_goal(state):
    g = ((state or {}).get("program") or {}).get("goal")
    return g if g in GOALS else DEFAULT_GOAL


def set_program_goal(state, goal):
    if goal not in GOALS:
        raise ValueError("gecersiz hedef")
    state.setdefault("program", {"days": []})["goal"] = goal


def set_session_feel(state, session_id, feel):
    """Bitmis antrenmana 'Nasildi?' cevabini yazar (None = sil)."""
    if feel is not None and feel not in FEELS:
        raise ValueError("gecersiz geri bildirim")
    for s in state["history"]:
        if s.get("id") == session_id:
            if feel is None:
                s.pop("feel", None)
            else:
                s["feel"] = feel
            return True
    return False


def _exercise_records(state, name, limit=RECORD_WINDOW):
    """Hareketin gecmisteki (deload HARIC, calisma seti olan) antrenman
    kayitlari, en yeniden eskiye: en agir agirlik, o agirliktaki setler,
    toplam tekrar, tarih ve antrenman sonu geri bildirimi."""
    records = []
    for sess in _history_newest_first(state):
        if sess.get("isDeload"):
            continue
        ex = next((e for e in sess["exercises"] if e["name"] == name), None)
        if not ex:
            continue
        working = [st for st in ex["sets"] if not st.get("isWarmup")]
        if not working:
            continue
        top_w = max(st["weight"] for st in working)
        top = [st for st in working if st["weight"] == top_w]
        records.append({"weight": top_w, "top": top, "reps": sum(st["reps"] for st in top),
                        "t": sess.get("startedAt") or 0, "feel": sess.get("feel")})
        if len(records) >= limit:
            break
    return records


def _floor_to_step(x, step):
    """x'i adimin katina ASAGI yuvarlar (makinede olmayan agirlik onermemek icin)."""
    if not step or step <= 0:
        return round(x, 2)
    return round(math.floor(x / step + 1e-9) * step, 2)


def _sessions_since_best(records):
    """Ayni agirlikta (en yeniden geriye kesintisiz) yapilan antrenmanlarda, en
    iyi toplam tekrarin ILK elde edildigi antrenmandan bu yana gecen antrenman
    sayisi. 0 = son antrenman yeni en iyiydi (gelisiyor)."""
    w = records[0]["weight"]
    same = []
    for r in records:
        if r["weight"] != w:
            break
        same.append(r["reps"])
    best = max(same)
    return max(i for i, v in enumerate(same) if v == best)


def suggested_weight_for(state, name, target_min, target_max, target_sets=None, now=None):
    """Uyarlanabilir ilerleme onerisi (RIR'siz).

    Karar sirasi:
      1. Ara verme: hareket 14+ gun yapilmadiysa %5 (28+ gun: %10) hafif basla.
      2. Tavan (cift ilerleme): ayni agirlikta hedef set kadar set ve hepsi tavan
         tekrarda, son N antrenmanda (ayardan 1/2). Antrenman sonu "Cok zordu"
         dendiyse 1 antrenman daha beklenir; "Kolay" dendiyse beklenmez.
         Artis buyuklugu performansa gore: tavanin belirgin ustune cikildiysa ya
         da "Kolay" dendiyse 2 adim (en fazla ~%10).
      3. Duraklama: ayni agirlikta 3 antrenmandir yeni en iyi yoksa uyari, 4
         antrenmandir yoksa %10 geri cekilme (tekrarlari yeniden cikar).
      4. Aksi halde: tabanin altinda / aralikta.

    Hedef (tekrar araligi) girilmemisse Program'daki hedef profilinin araligi
    kullanilir (default_range=True).

    reason: "return" | "ceiling" | "ceiling-wait" | "ceiling-bw" | "incomplete" |
            "backoff" | "below" | "inrange"
    """
    records = _exercise_records(state, name)
    if not records:
        return None
    goal = program_goal(state)
    prof = GOALS[goal]
    default_range = target_min is None and target_max is None
    if default_range:
        target_min, target_max = prof["rep_min"], prof["rep_max"]
    elif target_max is None:
        target_max = target_min
    need = program_rules(state)["progressionSessions"]
    inc = increment_for(name, state)
    now = now_ms() if now is None else now

    latest = records[0]
    w = latest["weight"]
    info = {"sets_done": len(latest["top"]), "sets_target": target_sets,
            "need": need, "streak": 0, "plateau": False,
            "default_range": default_range, "rep_min": target_min, "rep_max": target_max,
            "goal": goal, "feel": latest.get("feel")}

    # 1) Ara verme
    gap_days = (now - latest["t"]) / 86400000.0 if latest["t"] else 0
    if gap_days >= RETURN_GAP_DAYS:
        factor = 0.90 if gap_days >= RETURN_LONG_GAP_DAYS else 0.95
        new_w = _floor_to_step(w * factor, inc) if inc > 0 else w
        if inc > 0 and new_w >= w:
            new_w = max(0.0, round(w - inc, 2))
        return {"weight": new_w, "reason": "return", "gap_days": int(gap_days),
                "cut_pct": int(round((1 - factor) * 100)), **info}

    def at_ceiling(rec):
        return all(st["reps"] >= target_max for st in rec["top"])

    def ready(rec):
        return at_ceiling(rec) and (target_sets is None or len(rec["top"]) >= target_sets)

    # 2) Tavan
    if at_ceiling(latest):
        if target_sets is not None and len(latest["top"]) < target_sets:
            return {"weight": w, "reason": "incomplete", **info}
        streak = 0
        for rec in records:
            if rec["weight"] == w and ready(rec):
                streak += 1
            else:
                break
        info["streak"] = streak
        feel = latest.get("feel")
        eff_need = need
        if feel == "hard":
            eff_need = need + 1          # cok zor geldiyse bir antrenman daha pekistir
        elif feel == "easy":
            eff_need = 1                 # kolay geldiyse beklemeye gerek yok
        info["need"] = eff_need
        if streak < eff_need:
            return {"weight": w, "reason": "ceiling-wait", **info}
        if inc <= 0:
            return {"weight": w, "reason": "ceiling-bw", **info}
        overshoot = min(st["reps"] for st in latest["top"]) - target_max
        steps = 1
        if overshoot >= prof["overshoot"] or feel == "easy":
            steps = 2
        steps = max(1, min(steps, int(math.floor(w * MAX_JUMP_FRACTION / inc + 1e-9))))
        return {"weight": round(w + steps * inc, 2), "reason": "ceiling", "step": inc,
                "steps": steps, "overshoot": max(0, overshoot), **info}

    # 3) Duraklama
    since_best = _sessions_since_best(records)
    info["since_best"] = since_best
    if since_best >= STALL_WARN_SESSIONS:
        info["plateau"] = True
    if since_best >= STALL_BACKOFF_SESSIONS and inc > 0 and w > 0:
        new_w = _floor_to_step(w * BACKOFF_FACTOR, inc)
        if new_w >= w:
            new_w = max(0.0, round(w - inc, 2))
        return {"weight": new_w, "reason": "backoff", **info}

    # 4) Taban / aralik
    below_floor = (not default_range and target_min is not None
                   and any(st["reps"] < target_min for st in latest["top"]))
    if below_floor:
        return {"weight": w, "reason": "below", **info}
    return {"weight": w, "reason": "inrange", **info}


def start_session(state, day_id=None, is_deload=False):
    # KOK NEDEN (detayli incelemede bulundu): devam eden bir antrenman varken
    # tekrar cagrilirsa (cift dokunma yarisi vb.) eskisi SESSIZCE silinip girilen
    # setler kayboluyordu. Artik zaten aktif bir seans varsa o aynen dondurulur
    # (kullanici kaldigi yerden devam eder).
    if state.get("activeSession"):
        return state["activeSession"]
    exercises = []
    day_name = None
    if day_id:
        day = next((d for d in state["program"]["days"] if d["id"] == day_id), None)
        if day:
            for item in day["exercises"]:
                target_sets = item.get("targetSets")
                if is_deload and target_sets:
                    target_sets = max(1, round(target_sets * 0.6))
                suggestion = None if is_deload else suggested_weight_for(
                    state, item["name"], item.get("targetRepsMin"), item.get("targetRepsMax"),
                    item.get("targetSets"))
                exercises.append({
                    "name": item["name"], "sets": [],
                    "targetSets": target_sets,
                    "targetRepsMin": item.get("targetRepsMin"), "targetRepsMax": item.get("targetRepsMax"),
                    "targetWeight": item.get("targetWeight"), "targetRIR": item.get("targetRIR"),
                    "restSeconds": item.get("restSeconds"),
                    "suggestedWeight": suggestion["weight"] if suggestion else None,
                    "suggestReason": suggestion["reason"] if suggestion else None,
                    "suggestInfo": ({k: v for k, v in suggestion.items()
                                     if k not in ("weight", "reason")} if suggestion else None),
                    # Antrenman SIRASINDA da hareket notunu gorebilsin diye
                    # (kullanicidan gelen istek) - programdaki notu aktif
                    # seansa da tasiyoruz, bkz. screens/program.py
                    # exercise_card()'daki "NOT" satiri.
                    "note": item.get("note"),
                })
            day_name = day["name"]
    state["activeSession"] = {
        "id": uid(), "startedAt": now_ms(), "exercises": exercises,
        "dayName": day_name, "dayId": day_id, "isDeload": bool(is_deload), "note": "",
    }
    return state["activeSession"]


def canonical_exercise_name(state, name):
    """Yazim farklarini (bosluk, buyuk/kucuk harf) mevcut bir hareketle
    eslestirir: "squat" -> "Squat". Eslesme yoksa temizlenmis adi dondurur."""
    name = clean_name(name)
    names = all_exercise_names(state)
    if name in names:
        return name
    lower = name.lower()
    return next((n for n in names if n.lower() == lower), name)


def add_exercise_to_session(state, name):
    """Aktif seansa hareket ekler. True: eklendi, False: zaten vardi / seans yok."""
    sess = state["activeSession"]
    name = canonical_exercise_name(state, name)
    if not sess or not name or any(e["name"] == name for e in sess["exercises"]):
        return False
    item = {"name": name, "sets": []}
    # Programda olmayan (antrenman sirasinda eklenen) harekette de gecmise gore
    # artis onerisi hesaplanir (hedefsiz: varsayilan tekrar araligi, set sarti yok).
    suggestion = None if sess.get("isDeload") else suggested_weight_for(state, name, None, None, None)
    if suggestion:
        item["suggestedWeight"] = suggestion["weight"]
        item["suggestReason"] = suggestion["reason"]
        item["suggestInfo"] = {k: v for k, v in suggestion.items() if k not in ("weight", "reason")}
    sess["exercises"].append(item)
    return True


def add_set(state, ex_index, weight, reps, is_warmup=False, rir=None):
    sess = state["activeSession"]
    ex = sess["exercises"][ex_index]
    prev_max = max_weight_for(state, ex["name"])
    prev_e1rm = best_e1rm_for(state, ex["name"])
    # Ayni antrenmanda daha once girilen calisma setleri de "onceki rekor"un
    # parcasi: ayni agirligi ikinci kez girince yeniden PR denmesin.
    for earlier in ex["sets"]:
        if not earlier.get("isWarmup"):
            prev_max = max(prev_max, earlier["weight"])
            prev_e1rm = max(prev_e1rm, estimated_1rm(earlier["weight"], earlier["reps"]))
    weight = float(weight)
    reps = int(reps)
    # 0 kg gecerli (vucut agirligi hareketleri); negatif agirlik ve 0 tekrar degil.
    if not (weight >= 0) or weight == float("inf") or reps < 1:
        raise ValueError("gecersiz set: agirlik >= 0 ve tekrar >= 1 olmali")
    s = {"weight": weight, "reps": reps}
    if is_warmup:
        s["isWarmup"] = True
    if rir is not None:
        s["rir"] = int(rir)
    ex["sets"].append(s)
    # PR = hareketin daha once gecmiste kaydi varsa VE (agirlik rekoru YA DA
    # tahmini 1TM rekoru). Ilk kez yapilan harekette PR denmez.
    is_pr = False
    if not is_warmup and prev_max > 0:
        is_pr = (s["weight"] > prev_max
                 or estimated_1rm(s["weight"], s["reps"]) > prev_e1rm + 1e-9)
    return is_pr


def remove_set(state, ex_index, set_index):
    """Seti siler ve silinen seti dondurur (geri alma icin)."""
    return state["activeSession"]["exercises"][ex_index]["sets"].pop(set_index)


def restore_set(state, ex_index, set_index, removed):
    """remove_set()'in geri alinmasi: seti eski yerine koyar."""
    sets = state["activeSession"]["exercises"][ex_index]["sets"]
    sets.insert(max(0, min(set_index, len(sets))), removed)


def update_set(state, ex_index, set_index, weight, reps, rir=None):
    """Mevcut setin agirlik/tekrar/RIR degerlerini degistirir (isinma isareti
    korunur). Gecersiz degerde ValueError, set degismez."""
    s = state["activeSession"]["exercises"][ex_index]["sets"][set_index]
    weight = float(weight)
    reps = int(reps)
    if not (weight >= 0) or weight == float("inf") or reps < 1:
        raise ValueError("gecersiz set: agirlik >= 0 ve tekrar >= 1 olmali")
    s["weight"] = weight
    s["reps"] = reps
    if rir is None:
        s.pop("rir", None)
    else:
        s["rir"] = int(rir)


def session_has_working_sets(sess):
    return any(not st.get("isWarmup")
               for ex in (sess or {}).get("exercises", []) for st in ex.get("sets", []))


def finish_session(state):
    """Aktif seansi bitirir. True: gecmise kaydedildi; False: kaydedilecek
    CALISMA seti yoktu (bos / sadece isinma), seans kaydedilmeden kapatildi -
    boylece gecmise bos kayit dusmez ve "SIRADA" gun sirasi ilerlemez."""
    sess = state["activeSession"]
    if not sess:
        return False
    state["activeSession"] = None
    if not session_has_working_sets(sess):
        return False
    state["history"].insert(0, sess)
    return True


def discard_session(state):
    state["activeSession"] = None


def remove_history_session(state, session_id):
    """Gecmisten TEK BIR antrenman kaydini kalici olarak siler (geri alinamaz)."""
    state["history"] = [s for s in state["history"] if s["id"] != session_id]


# ---------------------------------------------------------------------------
# Program (gun) yonetimi
# ---------------------------------------------------------------------------
def add_program_day(state):
    n = len(state["program"]["days"]) + 1
    day = {"id": uid(), "name": f"Gün {n}", "exercises": []}
    state["program"]["days"].append(day)
    return day


def delete_program_day(state, day_id):
    state["program"]["days"] = [d for d in state["program"]["days"] if d["id"] != day_id]


def move_program_day(state, day_id, direction):
    days = state["program"]["days"]
    idx = next((i for i, d in enumerate(days) if d["id"] == day_id), -1)
    target = idx + direction
    if idx < 0 or target < 0 or target >= len(days):
        return
    days[idx], days[target] = days[target], days[idx]


def duplicate_program_day(state, day_id):
    days = state["program"]["days"]
    day = next((d for d in days if d["id"] == day_id), None)
    if not day:
        return None
    copy = {"id": uid(), "name": day["name"] + " (Kopya)",
            "exercises": [dict(e) for e in day["exercises"]]}
    idx = next(i for i, d in enumerate(days) if d["id"] == day_id)
    days.insert(idx + 1, copy)
    return copy


def set_day_exercise_target(state, day_id, name, target_sets=None, target_reps_min=None,
                             target_reps_max=None, target_weight=None, target_rir=None,
                             rest_seconds=None, muscle_groups=None, note=None):
    # KOK NEDEN (kullanicidan gelen istek - "bazı hareketlere not eklemek
    # istiyorum"): bu fonksiyon HER cagrildiginda "obj" dict'ini SIFIRDAN
    # kuruyor (var olan alanlari KORUMUYOR) - yani "note" parametresi
    # eklenmeseydi, sadece hedef degerlerini (set/tekrar/agirlik) guncellemek
    # icin bu fonksiyon cagrildiginda mevcut not SESSIZCE silinirdi. Tek
    # cagiran yer (screens/program.py open_target_editor -> do_save) ayni
    # popup'ta hem hedefleri HEM notu duzenledigi icin note'u da HER ZAMAN
    # (degismemis olsa bile) buraya geciyor - obj yine tam olarak
    # yeniden kuruluyor ama artik notu da icine alarak.
    day = next(d for d in state["program"]["days"] if d["id"] == day_id)
    idx = next((i for i, e in enumerate(day["exercises"]) if e["name"] == name), -1)
    obj = {"name": name, "targetSets": target_sets, "targetRepsMin": target_reps_min,
           "targetRepsMax": target_reps_max, "targetWeight": target_weight,
           "targetRIR": target_rir, "restSeconds": rest_seconds, "note": note or None}
    if idx >= 0:
        day["exercises"][idx] = obj
    else:
        day["exercises"].append(obj)
    if muscle_groups is not None:
        state["muscleGroups"][name] = list(muscle_groups)
    # Aktif bir seansta ayni gunden ayni hareket varsa canli guncelle
    sess = state["activeSession"]
    if sess and sess.get("dayId") == day_id:
        active_ex = next((e for e in sess["exercises"] if e["name"] == name), None)
        if active_ex:
            active_ex.update({k: v for k, v in obj.items() if k != "name"})


def rename_exercise(state, old, new):
    """Bir hareketin adini HER YERDE (program gunleri, gecmis antrenmanlar,
    aktif seans, kutuphane listesi, kas grubu eslemesi) toplu olarak
    degistirir; setler/agirliklar/tarihler aynen kalir. Hareketler gecmise
    ISIM uzerinden bagli oldugu icin, gecmisi korumanin tek yolu budur.

    Donus: (ok, mesaj). Basarisizsa HICBIR sey degismez (once dogrulama,
    sonra uygulama). Reddedilen durumlar: bos/ayni isim, ve yeni isim ayni
    gunde/ayni antrenmanda ZATEN varsa (birlestirmek set verisini karistirir).
    """
    new = clean_name(new)
    if not new:
        return False, "Yeni isim boş olamaz."
    if new == old:
        return False, "Yeni isim eskisiyle aynı."
    # Buyuk/kucuk harf farkiyla mevcut bir harekete denk geliyorsa o adi kullan
    # ("squat" yazilirsa var olan "Squat" ile birlesir, yeni bir ikiz olusmaz).
    # old'in kendisi (ör. "squat" -> "Squat" duzeltmesi) haric.
    lower = new.lower()
    match = next((n for n in all_exercise_names(state) if n.lower() == lower and n != old), None)
    if match:
        new = match

    containers = [d["exercises"] for d in state["program"]["days"]]
    containers += [s["exercises"] for s in state["history"]]
    if state.get("activeSession"):
        containers.append(state["activeSession"]["exercises"])
    for exs in containers:
        names = {e["name"] for e in exs}
        if old in names and new in names:
            return False, f'"{new}" adlı hareket aynı günde/antrenmanda zaten var; önce birini kaldır.'

    # Artis kategorisini (izolasyon/vucut agirligi...) yeni ada tasi - yoksa
    # yeniden adlandirilan hareket "compound" sayilip yanlis artis onerilirdi.
    cat = increment_category_for(old, state)
    for exs in containers:
        for e in exs:
            if e["name"] == old:
                e["name"] = new
    if new not in EXERCISE_INCREMENT:
        state.setdefault("incrementOverrides", {})[new] = cat
    # Kullanicinin makineye gore sectigi artis adimi da yeni ada tasinir.
    steps = state.setdefault("incrementSteps", {})
    if old in steps:
        moved = steps.pop(old)           # tasi: eski ad kayitta artik kalmasin
        steps.setdefault(new, moved)
    # Hazir bir hareketin eski adi secicide kalmasin.
    hidden = state.setdefault("hiddenDefaults", [])
    if old in DEFAULT_EXERCISES and old not in hidden:
        hidden.append(old)
    if new in hidden:
        hidden.remove(new)

    state["library"] = list(dict.fromkeys(new if n == old else n for n in state["library"]))
    mg = state.get("muscleGroups") or {}
    if old in mg:
        groups = mg.pop(old)
        mg.setdefault(new, groups)
    return True, "Hareket adı güncellendi."


def remove_exercise_from_day(state, day_id, idx):
    day = next(d for d in state["program"]["days"] if d["id"] == day_id)
    day["exercises"].pop(idx)


def move_day_exercise(state, day_id, idx, direction):
    """Bir gunun icindeki hareketlerin SIRASINI degistirir (kullanicidan
    gelen istek - "eklediğim hareketlerin yerlerini nasıl değiştirebilirim").

    move_program_day() ile AYNI desen (bkz. yukarida) - sadece gunler
    arasinda degil, TEK bir gunun kendi hareket listesi icinde calisiyor.
    idx/direction sinirlarin disina cikarsa (ör. ilk hareketi yukari,
    son hareketi asagi tasimaya calismak) SESSIZCE hicbir sey yapmaz -
    move_program_day de ayni sekilde davraniyor, UI tarafinda ayrica bir
    "devre disi" gorunumu yok (butonlar her zaman gorunur, sinirda no-op)."""
    day = next((d for d in state["program"]["days"] if d["id"] == day_id), None)
    if not day:
        return
    exercises = day["exercises"]
    target = idx + direction
    if idx < 0 or idx >= len(exercises) or target < 0 or target >= len(exercises):
        return
    exercises[idx], exercises[target] = exercises[target], exercises[idx]


def next_suggested_day_id(state):
    days = state["program"]["days"]
    if not days:
        return None
    for s in _history_newest_first(state):
        if s.get("dayId"):
            idx = next((i for i, d in enumerate(days) if d["id"] == s["dayId"]), -1)
            if idx >= 0:
                return days[(idx + 1) % len(days)]["id"]
    return days[0]["id"]


# ---------------------------------------------------------------------------
# Gelecek antrenmanlar onizlemesi
# ---------------------------------------------------------------------------
_TREND_BY_REASON = {
    "ceiling": "up", "backoff": "down", "return": "down",
    "ceiling-wait": "same", "inrange": "same", "below": "same",
    "incomplete": "same", "ceiling-bw": "same",
}


def upcoming_workouts(state, count=None, now=None):
    """Siradaki antrenmandan baslayarak program rotasyonundaki sonraki
    antrenmanlar ve her harekette BUGUNKU kayitlara gore ne onerilecegi.

    count verilmezse programin haftalik gun sayisi (bir haftalik plan).
    Program 2 gunluk ama haftada 4 gun ise gunler tekrar eder.

    Her oge: {"order", "day", "repeat", "exercises": [...], "up", "down", "new"}
    Her hareket: {"name", "target" (programdaki hareket sozlugu),
                  "suggestion" (suggested_weight_for sonucu ya da None),
                  "trend" ("up" | "same" | "down" | "new"),
                  "depends" (ayni hareket onizlemede daha once geciyor ->
                             o antrenmanin sonucu bu oneriyi degistirebilir)}
    Hicbir sey kaydetmez / degistirmez.
    """
    prog = state.get("program") or {}
    days = [d for d in (prog.get("days") or []) if isinstance(d, dict)]
    if not days:
        return []
    if count is None:
        count = prog.get("daysPerWeek") or len(days) or 3
    try:
        count = int(count)
    except (TypeError, ValueError):
        count = len(days)
    count = max(1, min(count, 14))
    start_id = next_suggested_day_id(state)
    start = next((i for i, d in enumerate(days) if d.get("id") == start_id), 0)
    out = []
    seen_days, seen_names = set(), set()
    for k in range(count):
        day = days[(start + k) % len(days)]
        repeat = day.get("id") in seen_days
        seen_days.add(day.get("id"))
        exs = []
        day_names = set()
        for ex in day.get("exercises") or []:
            name = ex.get("name")
            if not name:
                continue
            sug = suggested_weight_for(state, name, ex.get("targetRepsMin"), ex.get("targetRepsMax"),
                                       ex.get("targetSets"), now=now)
            trend = "new" if sug is None else _TREND_BY_REASON.get(sug.get("reason"), "same")
            exs.append({"name": name, "target": ex, "suggestion": sug, "trend": trend,
                        "depends": name in seen_names})
            day_names.add(name)
        seen_names |= day_names
        out.append({
            "order": k + 1, "day": day, "repeat": repeat, "exercises": exs,
            "up": sum(1 for e in exs if e["trend"] == "up"),
            "down": sum(1 for e in exs if e["trend"] == "down"),
            "new": sum(1 for e in exs if e["trend"] == "new"),
        })
    return out


def all_exercise_names(state):
    hidden = set(state.get("hiddenDefaults") or [])
    names = (set(DEFAULT_EXERCISES) - hidden) | set(state["library"])
    for s in state["history"]:
        for e in s["exercises"]:
            names.add(e["name"])
    if state["activeSession"]:
        for e in state["activeSession"]["exercises"]:
            names.add(e["name"])
    return sorted(names)


# ---------------------------------------------------------------------------
# Gecmis karsilastirmasi
# ---------------------------------------------------------------------------
def rir_badge_info(s, ex):
    """Bir setin RIR degerini hedef RIR ile karsilastirip kisa bir etiket
    dondurur: 'easy' (cok kolay, agirlik artir), 'hard' (cok zor, hafiflet),
    'ontarget' (tam hedefte), 'neutral' (hedef yoksa, sadece deger)."""
    if s.get("rir") is None:
        return None
    rir = s["rir"]
    target_rir = ex.get("targetRIR")
    if target_rir is None:
        return {"text": f"RIR {rir}", "kind": "neutral"}
    diff = rir - target_rir
    if diff >= 2:
        return {"text": f"RIR {rir} · artır", "kind": "easy"}
    if diff <= -2:
        return {"text": f"RIR {rir} · hafiflet", "kind": "hard"}
    return {"text": f"RIR {rir} · hedefte", "kind": "ontarget"}


def history_exercise_compare(ex):
    has_target = bool(ex.get("targetSets") or ex.get("targetRepsMin") or ex.get("targetRepsMax") or ex.get("targetWeight"))
    working = [s for s in ex["sets"] if not s.get("isWarmup")]
    best_weight = max((s["weight"] for s in working), default=0)
    weight_diff_kg = None  # sadece agirlik-hedefi dalinda doldurulur (asagida)

    if not working and has_target:
        delta = ("none", "SET GİRİLMEDİ")
    elif ex.get("targetWeight"):
        # NOT: burada kg-sabit bir metin YAZMIYORUZ artik - core.py agirlik
        # birimini (kg/lb) bilmiyor/bilmemeli. Ham kg farkini weight_diff_kg
        # olarak donduruyoruz; main.py bunu kullanicinin sectigi birimde
        # kendi formatliyor (bkz. HistoryScreen.session_card).
        diff = round(best_weight - ex["targetWeight"], 2)
        weight_diff_kg = diff
        if diff > 0:
            delta = ("up", None)
        elif diff < 0:
            delta = ("down", None)
        else:
            delta = ("eq", "HEDEFTE")
    elif working and (ex.get("targetRepsMin") or ex.get("targetRepsMax")):
        # Cogu program agirlik hedefi degil tekrar araligi kullaniyor (ornegin
        # 3x6-8). Bu durumda gercek performansi araliga gore degerlendiriyoruz:
        # tum setler tavana ulastiysa ilerleme zamani, herhangi biri tabanin
        # altinda kaldiysa hedefin altinda, aksi halde araliktayiz demektir.
        rmin = ex.get("targetRepsMin") or 0
        rmax = ex.get("targetRepsMax") or rmin
        reps = [s["reps"] for s in working]
        if rmax and all(r >= rmax for r in reps):
            delta = ("up", "▲ TAVANA ULAŞTI")
        elif rmin and any(r < rmin for r in reps):
            delta = ("down", "▼ HEDEFİN ALTINDA")
        else:
            delta = ("eq", "ARALIKTA")
    else:
        delta = (None, None)

    sets_badge = None
    if ex.get("targetSets"):
        done = len(working)
        sets_badge = (done, ex["targetSets"], "ok" if done >= ex["targetSets"] else "under")

    return {"hasTarget": has_target, "delta": delta, "setsBadge": sets_badge, "bestWeight": best_weight,
            "weightDiffKg": weight_diff_kg}


# ---------------------------------------------------------------------------
# Rapor: haftalik/aylik ozet + kas grubu hacmi
# ---------------------------------------------------------------------------
def period_key(ts_ms, period):
    dt = datetime.fromtimestamp(ts_ms / 1000)
    if period == "week":
        start = dt - timedelta(days=dt.weekday())
        start = start.replace(hour=0, minute=0, second=0, microsecond=0)
        return int(start.timestamp() * 1000)
    start = dt.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    return int(start.timestamp() * 1000)


def compute_all_prs(state):
    running_max = {}
    prs = []
    for s in sorted(state["history"], key=lambda x: x["startedAt"]):
        for ex in s["exercises"]:
            working = [st for st in ex["sets"] if not st.get("isWarmup")]
            if not working:
                continue
            best = max(st["weight"] for st in working)
            if best > running_max.get(ex["name"], 0):
                # "first": hareketin ILK kaydi - gercek bir rekor degil (add_set'teki
                # "ilk kez yapilan harekette PR denmez" kuraliyla tutarli); rapor
                # sayaci ve rekor zaman cizelgesi bunlari saymaz.
                prs.append({"name": ex["name"], "date": s["startedAt"], "weight": best,
                            "first": ex["name"] not in running_max})
                running_max[ex["name"]] = best
    return prs


def muscle_group_volume(state, period, cur_key):
    counts = {}
    for s in state["history"]:
        if period_key(s["startedAt"], period) != cur_key:
            continue
        for ex in s["exercises"]:
            working = len([st for st in ex["sets"] if not st.get("isWarmup")])
            if not working:
                continue
            for g in state["muscleGroups"].get(ex["name"], []):
                counts[g] = counts.get(g, 0) + working
    return sorted(counts.items(), key=lambda x: -x[1])


def weekly_tonnage_trend(state, weeks=8, now_ms_value=None):
    """Son `weeks` hafta icin (EN ESKI -> EN YENI sirada) haftalik toplam
    tonaji dondurur - [{"weekStart": <ms>, "tonnage": <kg>}, ...]. Hic
    antrenman yapilmamis haftalar da listede 0 olarak yer alir (ekranda
    surekli/kesintisiz bir zaman ekseni gostermek icin - bos haftalar
    grafikten kaybolursa "bu hafta hic calismadim" bilgisi de kaybolur).

    KOK NEDEN (UX incelemesi - Rapor ekrani): rapor ekrani sadece TEK bir
    haftanin (mevcut haftanin) sayilarini gosteriyordu - kullanici zaman
    icinde ILERLIYOR mu geriliyor mu hicbir sekilde goremiyordu, her
    ziyarette sadece "su anki" durumu gorurdu. Bu fonksiyon Rapor
    ekranindaki basit bir cubuk grafigin veri kaynagidir.
    """
    now = now_ms_value if now_ms_value is not None else now_ms()
    cur_week_start = period_key(now, "week")
    # KOK NEDEN: sabit 7*24 saat cikarmak, yaz/kis saati gecen bolgelerde
    # (Avrupa vb.) yerel gece yarisini kaydirip hafta anahtarlarinin hic
    # eslesmemesine yol aciyordu. Yerel tarihten takvim haftasi geri gidiyoruz.
    cur_dt = datetime.fromtimestamp(cur_week_start / 1000)
    week_starts = [int((cur_dt - timedelta(weeks=i)).timestamp() * 1000)
                   for i in range(weeks - 1, -1, -1)]
    totals = {w: 0.0 for w in week_starts}
    for s in state["history"]:
        wk = period_key(s["startedAt"], "week")
        if wk in totals:
            totals[wk] += session_tonnage(s)
    return [{"weekStart": w, "tonnage": totals[w]} for w in week_starts]


def set_default_increment_kg(state, step_kg):
    """Genel varsayilan artis adimini ayarlar; gecersizse ValueError."""
    v = _num(step_kg)
    if v is None or not (MIN_INCREMENT_STEP_KG <= v <= MAX_INCREMENT_STEP_KG):
        raise ValueError("gecersiz artis adimi")
    state.setdefault("settings", {})["defaultIncrementKg"] = round(v, 4)
    prog = state.get("program")
    if isinstance(prog, dict) and isinstance(prog.get("rules"), dict):
        prog["rules"]["defaultIncrementKg"] = round(v, 4)


# ---------------------------------------------------------------------------
# Gelisim (Asama 2): haftalik kas grubu hacmi, deload zamani, hareket gelisimi
# ---------------------------------------------------------------------------
DAY_MS = 86400000
# Kas grubu basina haftalik calisma seti hedefi (hedef profiline gore).
VOLUME_TARGETS = {"hypertrophy": (10, 20), "strength": (6, 15), "mixed": (8, 18)}
DELOAD_WEEKS_SOFT = 4      # bu kadar haftadan sonra duraklama/zorlanma varsa deload
DELOAD_WEEKS_HARD = 6      # bu kadar haftadan sonra her durumda deload
DELOAD_SNOOZE_DAYS = 7


def weekly_volume_status(state, now=None):
    """Son 7 gundeki kas grubu basina calisma seti sayisi ve hedef araliga gore
    durumu. Takvim haftasi yerine kayan 7 gun: hafta basinda her grup "az"
    gorunmesin. Son 28 gunde calisilmis ama son 7 gunde hic calisilmamis gruplar
    0 setle listelenir. Son 7 gunde deload yapildiysa deload_week=True (az
    hacim beklenen durum, uyari verilmez)."""
    now = now_ms() if now is None else now
    lo, hi = VOLUME_TARGETS[program_goal(state)]
    counts, seen, deload_week = {}, set(), False
    groups_map = state.get("muscleGroups") or {}
    for s in state["history"]:
        age = now - (s.get("startedAt") or 0)
        if age < 0 or age >= 28 * DAY_MS:
            continue
        recent = age < 7 * DAY_MS
        if recent and s.get("isDeload"):
            deload_week = True
        for ex in s["exercises"]:
            n = len([st for st in ex["sets"] if not st.get("isWarmup")])
            if not n:
                continue
            for g in groups_map.get(ex["name"], []):
                seen.add(g)
                if recent:
                    counts[g] = counts.get(g, 0) + n
    items = []
    for g in seen:
        c = counts.get(g, 0)
        status = "low" if c < lo else ("high" if c > hi else "ok")
        items.append({"group": g, "sets": c, "status": status})
    items.sort(key=lambda x: (-x["sets"], x["group"]))
    return {"items": items, "range": (lo, hi), "deload_week": deload_week}


def _targets_for(state, name):
    """Programdaki ilk gun hedefinden (min, max, set); yoksa (None, None, None)."""
    for d in (state.get("program") or {}).get("days", []):
        for e in d.get("exercises", []):
            if e.get("name") == name:
                return e.get("targetRepsMin"), e.get("targetRepsMax"), e.get("targetSets")
    return None, None, None


def _recent_exercise_names(state, now, days):
    names = []
    for s in _history_newest_first(state):
        if now - (s.get("startedAt") or 0) >= days * DAY_MS:
            break
        for ex in s["exercises"]:
            if ex["name"] not in names and any(not st.get("isWarmup") for st in ex["sets"]):
                names.append(ex["name"])
    return names


def stalled_exercises(state, now=None, days=21):
    """Son `days` gunde yapilmis ve su an duraklamada (plato / geri cekilme)
    olan hareketler."""
    now = now_ms() if now is None else now
    out = []
    for name in _recent_exercise_names(state, now, days):
        tmin, tmax, tsets = _targets_for(state, name)
        sug = suggested_weight_for(state, name, tmin, tmax, tsets, now=now)
        if sug and (sug.get("plateau") or sug["reason"] == "backoff"):
            out.append(name)
    return out


def deload_advice(state, now=None):
    """Deload zamani geldi mi? Son deload'dan (ya da hic yapilmadiysa en bastan)
    bu yana antrenman yapilan hafta sayisina, duraklayan hareketlere ve son
    antrenmanlardaki "Cok zordu" geri bildirimine bakar.
      - 6+ hafta: her durumda oner
      - 4+ hafta ve (2+ hareket duraklamada ya da son 3 antrenmanin 2+'si cok zor)
    Son 7 gunde deload yapildiysa ya da kullanici 'bu hafta degil' dediyse onermez."""
    now = now_ms() if now is None else now
    res = {"recommend": False, "weeks": 0, "stalled": [], "hard_recent": 0, "reasons": []}
    sessions = _history_newest_first(state)
    if not sessions:
        return res
    weeks = set()
    for s in sessions:
        if s.get("isDeload"):
            if now - (s.get("startedAt") or 0) < 7 * DAY_MS:
                return res
            break
        weeks.add(period_key(s.get("startedAt") or 0, "week"))
    res["weeks"] = len(weeks)
    res["stalled"] = stalled_exercises(state, now)
    res["hard_recent"] = sum(1 for s in sessions[:3] if s.get("feel") == "hard" and not s.get("isDeload"))
    snooze = _num((state.get("settings") or {}).get("deloadSnoozeUntil"))
    if snooze is not None and now < snooze:
        return res
    hard = program_rules(state)["deloadWeeks"] if isinstance((state.get("program") or {}).get("rules"), dict) \
        else DELOAD_WEEKS_HARD
    soft = max(3, hard - 2)
    if res["weeks"] >= hard:
        res["reasons"].append(f"{res['weeks']} haftadır deload yapmadın")
    elif res["weeks"] >= soft:
        if len(res["stalled"]) >= 2:
            res["reasons"].append(f"{len(res['stalled'])} hareket duraklamada")
        if res["hard_recent"] >= 2:
            res["reasons"].append("son antrenmanlar çok zor geldi")
        if res["reasons"]:
            res["reasons"].insert(0, f"{res['weeks']} haftadır deload yapmadın")
    res["recommend"] = bool(res["reasons"])
    return res


def snooze_deload(state, now=None, days=DELOAD_SNOOZE_DAYS):
    now = now_ms() if now is None else now
    state.setdefault("settings", {})["deloadSnoozeUntil"] = int(now + days * DAY_MS)


def exercise_progress(state, name, now=None):
    """Hareketin gelisimi: antrenman basina en iyi tahmini 1TM (vucut agirligi
    hareketlerinde en iyi tekrar), son 2 antrenmanin en iyisinin ondan onceki 2
    antrenmana gore degisimi (%) ve durum:
      "new" (1 antrenman) | "break" (14+ gun yapilmadi) | "stall" (duraklama) |
      "up" (+%1 ve ustu) | "down" (-%3 ve alti) | "flat"."""
    now = now_ms() if now is None else now
    raw = []
    for s in reversed(_history_newest_first(state)):          # eskiden yeniye
        if s.get("isDeload"):
            continue
        ex = next((e for e in s["exercises"] if e["name"] == name), None)
        if not ex:
            continue
        working = [st for st in ex["sets"] if not st.get("isWarmup")]
        if working:
            raw.append((s.get("startedAt") or 0, working))
    if not raw:
        return None
    by_reps = all(st["weight"] <= 0 for _, w in raw for st in w)
    pts = []
    for date, working in raw:
        top = max(st["weight"] for st in working)
        if by_reps:
            value = float(max(st["reps"] for st in working))
        else:
            value = round(max(estimated_1rm(st["weight"], st["reps"]) for st in working), 1)
        pts.append({"date": date, "value": value, "top": top})
    vals = [p["value"] for p in pts]
    if len(vals) >= 4:
        recent, base = max(vals[-2:]), max(vals[-4:-2])
    else:
        recent, base = vals[-1], vals[0]
    pct = round((recent - base) / base * 100, 1) if base > 0 else 0.0
    if len(pts) < 2:
        status = "new"
    elif now - pts[-1]["date"] >= RETURN_GAP_DAYS * DAY_MS:
        status = "break"
    else:
        tmin, tmax, tsets = _targets_for(state, name)
        sug = suggested_weight_for(state, name, tmin, tmax, tsets, now=now)
        if sug and (sug.get("plateau") or sug["reason"] == "backoff"):
            status = "stall"
        elif pct >= 1:
            status = "up"
        elif pct <= -3:
            status = "down"
        else:
            status = "flat"
    return {"name": name, "points": pts, "metric": "reps" if by_reps else "e1rm",
            "best": max(vals), "change_pct": pct, "status": status,
            "last": pts[-1]["date"], "sessions": len(pts)}


def progress_overview(state, now=None):
    """Gecmisi olan tum hareketlerin gelisim ozeti, en son yapilan en ustte."""
    now = now_ms() if now is None else now
    names = []
    for s in _history_newest_first(state):
        for ex in s["exercises"]:
            if ex["name"] not in names:
                names.append(ex["name"])
    out = []
    for n in names:
        p = exercise_progress(state, n, now)
        if p:
            out.append(p)
    out.sort(key=lambda p: -p["last"])
    return out


def recent_prs(state, limit=10):
    """Gercek rekorlar (hareketin ilk kaydi haric), en yeniden eskiye."""
    prs = [p for p in compute_all_prs(state) if not p.get("first")]
    prs.sort(key=lambda p: -p["date"])
    return prs[:limit]


# ---------------------------------------------------------------------------
# Program profilleri: birden fazla program (biri aktif), programa ozel
# ilerleme kurallari ve sablondan program olusturma.
#
# Aktif program state["program"]'da (tum eski kod oradan okumaya devam eder),
# diger programlar state["programLibrary"] listesinde. Etkinlestirmek = yer
# degistirmek. Hareket gecmisi programdan BAGIMSIZ (isimle eslesir), program
# degistirince kaybolmaz.
# ---------------------------------------------------------------------------
DEFAULT_DELOAD_WEEKS = {"hypertrophy": 6, "strength": 5, "mixed": 6}
DELOAD_WEEK_CHOICES = (4, 5, 6, 8)

# (hareket, ana hareket mi?) - ana hareketler daha agir/az tekrar hedefi alir.
_C, _I = True, False
SPLITS = {
    "full": {
        "label": "Tam vücut", "desc": "Her antrenmanda tüm vücut · yeni başlayanlar için",
        "days_hint": "2–3 gün",
        "days": [
            ("Tam Vücut A", [("Squat", _C), ("Bench Press", _C), ("Barbell Row", _C),
                             ("Lateral Raise (Dumbbell/Cable)", _I), ("Barbell Curl", _I)]),
            ("Tam Vücut B", [("Romanian Deadlift (RDL)", _C), ("Overhead Press", _C), ("Lat Pulldown", _C),
                             ("Leg Press", _C), ("Triceps Pushdown", _I)]),
            ("Tam Vücut C", [("Deadlift", _C), ("Incline Dumbbell Press", _C), ("Cable Row", _C),
                             ("Leg Curl", _I), ("Calf Raise", _I)]),
        ],
    },
    "upperlower": {
        "label": "Üst / Alt", "desc": "Üst ve alt vücut dönüşümlü · dengeli",
        "days_hint": "2–4 gün",
        "days": [
            ("Üst A", [("Bench Press", _C), ("Barbell Row", _C), ("Overhead Press", _C),
                       ("Lat Pulldown", _C), ("Barbell Curl", _I), ("Triceps Pushdown", _I)]),
            ("Alt A", [("Squat", _C), ("Romanian Deadlift (RDL)", _C), ("Leg Press", _C),
                       ("Leg Curl", _I), ("Calf Raise", _I)]),
            ("Üst B", [("Incline Dumbbell Press", _C), ("Cable Row", _C), ("Pull-up", _C),
                       ("Lateral Raise (Dumbbell/Cable)", _I), ("Dumbbell Hammer Curl", _I),
                       ("Overhead Triceps Extension", _I)]),
            ("Alt B", [("Deadlift", _C), ("Bulgarian Split Squat", _C), ("Hip Thrust", _C),
                       ("Leg Extension", _I), ("Seated Calf Raise", _I)]),
        ],
    },
    "ppl": {
        "label": "İtme / Çekme / Bacak", "desc": "Hareket türüne göre · yüksek hacim",
        "days_hint": "3–6 gün",
        "days": [
            ("İtme A", [("Bench Press", _C), ("Overhead Press", _C), ("Incline Dumbbell Press", _C),
                        ("Lateral Raise (Dumbbell/Cable)", _I), ("Triceps Pushdown", _I)]),
            ("Çekme A", [("Barbell Row", _C), ("Lat Pulldown", _C), ("Face Pull", _I),
                         ("Barbell Curl", _I), ("Dumbbell Hammer Curl", _I)]),
            ("Bacak A", [("Squat", _C), ("Romanian Deadlift (RDL)", _C), ("Leg Press", _C),
                         ("Leg Curl", _I), ("Calf Raise", _I)]),
            ("İtme B", [("Incline Bench Press", _C), ("Dumbbell Shoulder Press", _C), ("Cable Fly", _I),
                        ("Lateral Raise (Dumbbell/Cable)", _I), ("Overhead Triceps Extension", _I)]),
            ("Çekme B", [("Deadlift", _C), ("Pull-up", _C), ("Cable Row", _C),
                         ("Face Pull", _I), ("Barbell Curl", _I)]),
            ("Bacak B", [("Leg Press", _C), ("Bulgarian Split Squat", _C), ("Hip Thrust", _C),
                         ("Leg Extension", _I), ("Seated Calf Raise", _I)]),
        ],
    },
    "custom": {"label": "Özel", "desc": "Boş başla, günleri kendin oluştur", "days_hint": "", "days": []},
}
SPLIT_ORDER = ("full", "upperlower", "ppl", "custom")

# Hedefe gore sablon hedefleri: (set, tekrar min, tekrar max)
TEMPLATE_TARGETS = {
    "hypertrophy": {True: (3, 6, 10), False: (3, 10, 15)},
    "strength": {True: (4, 3, 6), False: (3, 8, 12)},
    "mixed": {True: (4, 5, 8), False: (3, 8, 12)},
}


def _clean_rules(rules, goal):
    ps = 1 if _num(rules.get("progressionSessions")) == 1 else 2
    inc = _num(rules.get("defaultIncrementKg"))
    if inc is None or not (MIN_INCREMENT_STEP_KG <= inc <= MAX_INCREMENT_STEP_KG):
        inc = DEFAULT_INCREMENT_KG
    dw = _num(rules.get("deloadWeeks"))
    dw = int(dw) if dw is not None and 3 <= dw <= 12 else DEFAULT_DELOAD_WEEKS.get(goal, 6)
    return {"progressionSessions": ps, "defaultIncrementKg": round(inc, 4), "deloadWeeks": dw}


def program_rules(state):
    """Aktif programin ilerleme kurallari. Program kural icermiyorsa (eski veri /
    testler) Ayarlar'daki eski degerlere duser."""
    prog = state.get("program") or {}
    r = prog.get("rules")
    if isinstance(r, dict):
        return _clean_rules(r, program_goal(state))
    settings = state.get("settings") or {}
    return _clean_rules({"progressionSessions": settings.get("progressionSessions"),
                         "defaultIncrementKg": settings.get("defaultIncrementKg")}, program_goal(state))


def set_program_rules(state, **kw):
    """Aktif programin kurallarini gunceller (bilinmeyen anahtar/gecersiz deger
    ValueError). Desteklenen: progressionSessions, defaultIncrementKg, deloadWeeks."""
    allowed = {"progressionSessions", "defaultIncrementKg", "deloadWeeks"}
    if set(kw) - allowed:
        raise ValueError("bilinmeyen kural")
    if "progressionSessions" in kw and kw["progressionSessions"] not in (1, 2):
        raise ValueError("gecersiz antrenman sayisi")
    if "defaultIncrementKg" in kw:
        v = _num(kw["defaultIncrementKg"])
        if v is None or not (MIN_INCREMENT_STEP_KG <= v <= MAX_INCREMENT_STEP_KG):
            raise ValueError("gecersiz artis adimi")
    if "deloadWeeks" in kw:
        v = _num(kw["deloadWeeks"])
        if v is None or not (3 <= v <= 12):
            raise ValueError("gecersiz deload sikligi")
    cur = program_rules(state)
    cur.update(kw)
    state["program"]["rules"] = _clean_rules(cur, program_goal(state))


def rules_summary(state):
    """Program ekraninda 'Nasil ilerler?' bolumu: [(baslik, aciklama), ...]."""
    r = program_rules(state)
    inc = r["defaultIncrementKg"]
    n = r["progressionSessions"]
    times = "1 antrenmanda" if n == 1 else "2 antrenman üst üste"
    return [
        ("Ağırlık artışı", f"Tüm setlerde tavan tekrara {times} ulaşınca +{inc:g} kg "
                           "(harekete özel adım verdiysen o)"),
        ("Duraklama", f"{STALL_WARN_SESSIONS + 1} antrenman yeni en iyi yoksa uyarı, "
                      f"{STALL_BACKOFF_SESSIONS + 1}.'de %10 hafifle"),
        ("Deload", f"{r['deloadWeeks']} haftada bir ya da birkaç hareket duraklayınca"),
    ]


def build_program(name, goal, split, days_per_week):
    """Sablondan yeni program (dict) kurar; state'e EKLEMEZ."""
    if goal not in GOALS or split not in SPLITS:
        raise ValueError("gecersiz hedef/bolunme")
    n = int(days_per_week)
    if not (1 <= n <= 7):
        raise ValueError("gecersiz gun sayisi")
    tpl = SPLITS[split]["days"]
    days = []
    if tpl:
        for label, exs in tpl[:n]:
            items = []
            for ex_name, compound in exs:
                ts, rmin, rmax = TEMPLATE_TARGETS[goal][compound]
                items.append({"name": ex_name, "targetSets": ts, "targetRepsMin": rmin,
                              "targetRepsMax": rmax, "targetWeight": None, "targetRIR": None})
            days.append({"id": uid(), "name": label, "exercises": items})
    else:
        days = [{"id": uid(), "name": f"Gün {i + 1}", "exercises": []} for i in range(n)]
    return {"id": uid(), "name": clean_name(name) or f"{GOALS[goal]['label']} · {SPLITS[split]['label']}",
            "goal": goal, "split": split, "daysPerWeek": n,
            "rules": _clean_rules({}, goal), "days": days}


def _ensure_identity(prog):
    # KOK NEDEN: yeni kurulumda default_state() programinda "id"/"name" yok
    # (sanitize_state'ten gecmemis olabilir) -> Programlar penceresi KeyError.
    if isinstance(prog, dict):
        if not prog.get("id"):
            prog["id"] = uid()
        if not isinstance(prog.get("name"), str) or not prog["name"].strip():
            prog["name"] = "Programım"
    return prog


def active_program_id(state):
    """Aktif programin kimligi (yoksa olusturulur)."""
    if not isinstance(state.get("program"), dict):
        state["program"] = {"days": [], "goal": DEFAULT_GOAL}
    return _ensure_identity(state["program"])["id"]


def all_programs(state):
    """[(program, aktif_mi), ...] - aktif program ilk sirada."""
    out = []
    if state.get("program"):
        out.append((_ensure_identity(state["program"]), True))
    out += [(_ensure_identity(p), False) for p in state.get("programLibrary") or []]
    return out


def _find_library_index(state, program_id):
    for i, p in enumerate(state.get("programLibrary") or []):
        if p.get("id") == program_id:
            return i
    return -1


def activate_program(state, program_id):
    """Kutuphanedeki programi aktif yapar (eski aktif kutuphaneye gecer).
    Antrenman surerken degistirilemez (ValueError)."""
    if (state.get("program") or {}).get("id") == program_id:
        return
    if state.get("activeSession"):
        raise ValueError("antrenman suruyor")
    i = _find_library_index(state, program_id)
    if i < 0:
        raise ValueError("program bulunamadi")
    lib = state.setdefault("programLibrary", [])
    new_active = lib.pop(i)
    if state.get("program"):
        lib.insert(0, _ensure_identity(state["program"]))
    state["program"] = new_active


def create_program(state, name, goal, split, days_per_week, activate=True):
    prog = build_program(name, goal, split, days_per_week)
    lib = state.setdefault("programLibrary", [])
    lib.append(prog)
    if activate:
        activate_program(state, prog["id"])
    return prog


def rename_program(state, program_id, name):
    name = clean_name(name)
    if not name:
        raise ValueError("bos ad")
    for p, _ in all_programs(state):
        if p.get("id") == program_id:
            p["name"] = name
            return
    raise ValueError("program bulunamadi")


def duplicate_program(state, program_id):
    src = next((p for p, _ in all_programs(state) if p.get("id") == program_id), None)
    if src is None:
        raise ValueError("program bulunamadi")
    cp = copy.deepcopy(src)
    cp["id"] = uid()
    cp["name"] = f"{src.get('name', 'Program')} (Kopya)"
    for d in cp.get("days", []):
        d["id"] = uid()
    state.setdefault("programLibrary", []).append(cp)
    return cp


def delete_program(state, program_id):
    """Sadece aktif OLMAYAN program silinir (aktif olani silmek icin once baska
    bir programa gec). Gecmis kayitlar silinmez."""
    if (state.get("program") or {}).get("id") == program_id:
        raise ValueError("aktif program silinemez")
    i = _find_library_index(state, program_id)
    if i < 0:
        raise ValueError("program bulunamadi")
    state["programLibrary"].pop(i)
