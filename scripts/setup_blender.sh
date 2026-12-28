#!/usr/bin/env bash
# Download, verify and unpack the exact Blender build used for the master render.
# Put the tarball in a cache directory so actions/cache can keep it between jobs.
set -euo pipefail

VERSION="4.5.9"
TAR="blender-${VERSION}-linux-x64.tar.xz"
URL="https://download.blender.org/release/Blender4.5/${TAR}"
SHA256="dcdc3eca6c9825bb35a8033b689c053f3cb5a9b0cd2a61b2eac2a49436b4ad3d"
CACHE="${BLENDER_CACHE:-$HOME/.cache/masala-blender}"
OPT="${BLENDER_OPT:-$HOME/.local/opt}"
TARBALL="$CACHE/$TAR"
DEST="$OPT/blender-${VERSION}-linux-x64"
BIN="$HOME/.local/bin"

mkdir -p "$CACHE" "$OPT" "$BIN"
if [ ! -s "$TARBALL" ] || ! printf '%s  %s\n' "$SHA256" "$TARBALL" | sha256sum -c - >/dev/null 2>&1; then
  echo "Downloading $URL"
  curl -fL --retry 5 --retry-delay 5 --connect-timeout 20 -sS -o "$TARBALL.part" "$URL"
  mv "$TARBALL.part" "$TARBALL"
fi
printf '%s  %s\n' "$SHA256" "$TARBALL" | sha256sum -c -

if [ ! -x "$DEST/blender" ]; then
  echo "Extracting $TARBALL"
  rm -rf "$DEST"
  tar -xf "$TARBALL" -C "$OPT"
fi
ln -sf "$DEST/blender" "$BIN/blender"
if [ -n "${GITHUB_PATH:-}" ]; then
  echo "$BIN" >> "$GITHUB_PATH"
fi
"$DEST/blender" --version | head -3
echo "BLENDER_OK $DEST/blender"
