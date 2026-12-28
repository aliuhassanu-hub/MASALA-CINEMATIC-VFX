#!/usr/bin/env bash
# Fetch the small third-party assets (CC0 HDRI + OFL fonts) at pinned URLs and verify their SHA-256.
# The hashes are identical to the files used for the original 1280x720 cut.
set -euo pipefail

ROOT="${1:-$(cd "$(dirname "$0")/.." && pwd)}"
FONTS_COMMIT="d50d12f162efc7bde4ce60f64b03949c56c9f317"

fetch() {
  local url="$1" dest="$2"
  mkdir -p "$(dirname "$dest")"
  if [ -s "$dest" ]; then
    echo "have $dest"
    return 0
  fi
  echo "fetch $url -> $dest"
  curl -fL --retry 5 --retry-delay 3 --connect-timeout 20 -sS -o "$dest.tmp" "$url"
  mv "$dest.tmp" "$dest"
}

fetch "https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/2k/shanghai_bund_2k.hdr" \
      "$ROOT/assets/hdri/shanghai_bund_2k.hdr"
fetch "https://raw.githubusercontent.com/google/fonts/${FONTS_COMMIT}/ofl/bebasneue/BebasNeue-Regular.ttf" \
      "$ROOT/assets/fonts/BebasNeue.ttf"
fetch "https://raw.githubusercontent.com/google/fonts/${FONTS_COMMIT}/ofl/anton/Anton-Regular.ttf" \
      "$ROOT/assets/fonts/Anton.ttf"
fetch "https://raw.githubusercontent.com/google/fonts/${FONTS_COMMIT}/ofl/oswald/Oswald%5Bwght%5D.ttf" \
      "$ROOT/assets/fonts/Oswald.ttf"
fetch "https://raw.githubusercontent.com/google/fonts/${FONTS_COMMIT}/ofl/playfairdisplay/PlayfairDisplay%5Bwght%5D.ttf" \
      "$ROOT/assets/fonts/PlayfairDisplay.ttf"
fetch "https://raw.githubusercontent.com/google/fonts/${FONTS_COMMIT}/ofl/notosansdevanagari/NotoSansDevanagari%5Bwdth%2Cwght%5D.ttf" \
      "$ROOT/assets/fonts/NotoSansDevanagari.ttf"

cd "$ROOT/assets"
sha256sum -c <<'EOF'
ed4be21489e86a915bc872072e7e6d83c163a2d2fbb1c260979f7b9224a3322b  hdri/shanghai_bund_2k.hdr
08e4623805102d819f58601e46e345648846075e363b2ceb23313c2d1c83ec73  fonts/BebasNeue.ttf
a4ba3a92350ebb031da0cb47630ac49eb265082ca1bc0450442f4a83ab947cab  fonts/Anton.ttf
5b38c246e255a12f5712d640d56bcced0472466fc68983d2d0410ec0457c2817  fonts/Oswald.ttf
c40f2293766a503bc70cce9e512ef844a4ccb7cbcde792fe2ea31d191917d8d6  fonts/PlayfairDisplay.ttf
14ec4af41f27482216d1c2229f417ff9b1425e1babb014e57d1d40d03229853e  fonts/NotoSansDevanagari.ttf
EOF
echo "ASSETS_OK root=$ROOT"
