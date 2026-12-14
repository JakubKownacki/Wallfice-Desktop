# Source from the build step on Linux x86_64. Use the same NSIS and 7-Zip
# in both workflows. Verify downloads before unpacking them without root.
toolroot="$(mktemp -d)"
(
  cd "$toolroot"
  while read -r digest archive; do
    curl -fsSL --proto '=https' --retry 3 "https://deb.debian.org/debian/pool/main/$archive" -o pkg.deb
    echo "$digest  pkg.deb" | sha256sum --check -
    dpkg-deb -x pkg.deb .
  done <<'PACKAGES'
103a3284c1a5356efa0aba90fdfc391c3cde8e7df8726377cef0f98471584047 n/nsis/nsis-common_3.11-1_all.deb
e6eb6ffb70f0df09e95dedb2d2cf55ad3c2679f7c2ae357d0c00cc4c83178690 n/nsis/nsis_3.11-1_amd64.deb
b2cb210bee3be6a10230b38b8645d71846d19364b157f44fd08e1a54cae1652f 7/7zip/7zip_25.01+dfsg-1~deb13u2_amd64.deb
PACKAGES
)
export NSISDIR="$toolroot/usr/share/nsis"
export PATH="$toolroot/usr/bin:$PATH"
export SEVENZIP="$toolroot/usr/lib/7zip/7z"
makensis -VERSION
"$SEVENZIP" i | grep -i nsis
if [ -n "${GITHUB_ENV:-}" ]; then
  echo "NSISDIR=$NSISDIR" >> "$GITHUB_ENV"
  echo "SEVENZIP=$SEVENZIP" >> "$GITHUB_ENV"
  echo "$toolroot/usr/bin" >> "$GITHUB_PATH"
fi
