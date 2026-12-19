"""CI: buildozer'i, on surum (rc/beta) build-tools paketlerini YOK SAYARAK calistirir.

KOK NEDEN (2026-12 derleme hatasi): buildozer 1.6, sdkmanager listesindeki EN
YENI build-tools surumunu secip kuruyor. Google "build-tools;38.0.0-rc2" on
surumunu yayinlayinca buildozer bunu packaging ile "38.0.0rc2"ye cevirip
sdkmanager'a o adla istedi; boyle bir paket olmadigi icin kurulum yapilmadi ve
derleme "Aidl not found" ile durdu. Buildozer'da surumu sabitleyen bir ayar yok.

DUZELTME: listeyi donduren metodu sarip on surumleri ayikliyoruz (kararli
surum yoksa eski davranis). Gerisi bire bir resmi buildozer istemcisi.
Kullanim (konteynerde): python3 scripts/ci_buildozer.py android debug
"""
import sys

import buildozer.targets.android as _android

_orig_list = _android.TargetAndroid._android_list_build_tools_versions


def _stable_build_tools_versions(self):
    versions = _orig_list(self)
    stable = [v for v in versions if not getattr(v, "is_prerelease", False)]
    skipped = [str(v) for v in versions if v not in stable]
    if stable and skipped:
        self.logger.info("ci_buildozer: on surum build-tools atlandi: {}".format(", ".join(skipped)))
        return stable
    return versions


_android.TargetAndroid._android_list_build_tools_versions = _stable_build_tools_versions

if __name__ == "__main__":
    from buildozer.scripts.client import main
    sys.argv = ["buildozer"] + sys.argv[1:]
    main()
