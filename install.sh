#!/bin/bash
# Cài / Install:   ./install.sh          (thêm --vi để đổi KlipperScreen sang tiếng Việt)
# Gỡ / Uninstall:  ./install.sh --remove
# Chạy trên máy in / Run on the printer itself.
set -euo pipefail
KS=${KLIPPERSCREEN_DIR:-$HOME/KlipperScreen}
CF=${KLIPPERSCREEN_CONF:-$HOME/printer_data/config/KlipperScreen.conf}
LUU=$CF.bak-nut-to; VIEC=${1:-}
case $VIEC in ""|--vi|--remove) ;; *) sed -n 2,4p "$0"; exit 2;; esac
[ -f "$KS/screen.py" ] || { echo "Không thấy KlipperScreen ở $KS / not found"; exit 1; }
if [ "$VIEC" = --remove ]; then
  rm -f "$KS/addons/nut_to.py"
  if [ -f "$LUU" ]; then mv "$LUU" "$CF"; elif [ -f "$LUU.moi" ]; then rm -f "$CF" "$LUU.moi"; fi
  echo "Đã gỡ, hãy khởi động lại KlipperScreen / Removed, restart KlipperScreen."; exit 0
fi
grep -q _load_addons "$KS/screen.py" ||
  { echo "KlipperScreen quá cũ, chưa có addon / too old, update it first"; exit 1; }
if [ ! -f "$CF" ]; then : > "$CF"; : > "$LUU.moi"
elif [ ! -f "$LUU" ] && [ ! -f "$LUU.moi" ]; then cp -p "$CF" "$LUU"; fi
mkdir -p "$KS/addons"; cp "$(dirname "$0")/nut_to.py" "$KS/addons/nut_to.py"
python3 - "$CF" "$VIEC" <<'PY'
import sys
p, viec = sys.argv[1:]
d = open(p, encoding="utf-8").read().split("\n")
moi = {"enable_addons": "True"}
if viec == "--vi":
    moi["language"] = "vi"
d = [x for x in d if not any(x.startswith(f"#~# {k} ") for k in moi)]
moi = [f"#~# {k} = {v}" for k, v in moi.items()]
if "#~# [main]" in d:
    i = d.index("#~# [main]") + 1
    d[i:i] = moi
else:
    d += ["#~# --- Do not edit below this line. This section is auto generated --- #~#",
          "#~#", "#~# [main]", *moi, "#~#"]
open(p, "w", encoding="utf-8").write("\n".join(d))
PY
echo "Xong, hãy khởi động lại KlipperScreen / Done, restart KlipperScreen:"
echo "  sudo systemctl restart KlipperScreen"
