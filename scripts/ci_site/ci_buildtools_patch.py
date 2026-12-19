"""CI: buildozer'in on surum (rc/beta) build-tools secmesini engeller.

KOK NEDEN (2026-12 derleme hatasi): buildozer 1.6, sdkmanager listesindeki EN
YENI build-tools surumunu secip kuruyor. Google "build-tools;38.0.0-rc2" on
surumunu yayinlayinca buildozer bunu packaging ile "38.0.0rc2"ye cevirip
sdkmanager'a o adla istedi; boyle bir paket olmadigi icin kurulum yapilmadi ve
derleme "Aidl not found" ile durdu. Buildozer'da surumu sabitleyen ayar yok.

DUZELTME: build-apk.yml, zz_ci_buildtools.pth dosyasini konteynerdeki
buildozer venv'inin site-packages klasorune baglar; Python acilirken .pth bu
modulu yukler (PYTHONPATH kullanilamaz: imajin giris betigi kullanici
degistirirken ortam degiskenlerini siliyor). SADECE "buildozer" komutunda
build-tools listesini donduren metodu sarip on surumleri ayiklar (kararli
surum yoksa eski davranis). Imajin kendi giris noktasi / kullanicisi aynen
kalir; diger tum python surecleri icin hicbir sey yapmaz.
"""
import os
import sys


def _apply():
    argv0 = os.path.basename(sys.argv[0]) if getattr(sys, "argv", None) and sys.argv[0] else ""
    if argv0 != "buildozer":
        return
    import buildozer.targets.android as android

    orig = android.TargetAndroid._android_list_build_tools_versions
    if getattr(orig, "_ci_stable", False):
        return

    def stable_build_tools_versions(self):
        versions = orig(self)
        stable = [v for v in versions if not getattr(v, "is_prerelease", False)]
        skipped = [str(v) for v in versions if v not in stable]
        if stable and skipped:
            self.logger.info("ci_site: on surum build-tools atlandi: {}".format(", ".join(skipped)))
            return stable
        return versions

    stable_build_tools_versions._ci_stable = True
    android.TargetAndroid._android_list_build_tools_versions = stable_build_tools_versions
    sys.stderr.write("ci_site: buildozer build-tools on surum filtresi etkin\n")


try:
    _apply()
except Exception as exc:  # CI yardimcisi derlemeyi asla kendisi bozmasin
    sys.stderr.write("ci_site: uygulanamadi: {!r}\n".format(exc))
