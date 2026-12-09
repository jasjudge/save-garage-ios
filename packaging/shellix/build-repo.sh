#!/bin/sh
# Builds the save-garage apk and a signed apk repository from it. Runs as root inside an Alpine container:
#
#   docker run --rm -v "$PWD:/src" -w /src -e SG_APK_PRIVKEY="$(cat save-garage.rsa)" alpine:3.25 \
#       sh packaging/shellix/build-repo.sh
#
# Needs dist/save-garage-<version>.tar.gz (git archive --prefix=save-garage-<version>/ HEAD) and the private key in
# SG_APK_PRIVKEY. Writes the repository to dist/repo: <arch>/APKINDEX.tar.gz and the apk for each arch Shellix and
# Alpine run on, plus the public key users install. The package is noarch (Python only), so one build serves them all.
set -eu

KEYNAME=save-garage.rsa
HERE=packaging/shellix
VERSION=$(sed -n 's/^pkgver=//p' "$HERE/APKBUILD")
TARBALL="dist/save-garage-$VERSION.tar.gz"
ARCHES="aarch64 x86_64 armv7"

[ -f "$TARBALL" ] || { echo "missing $TARBALL" >&2; exit 1; }
[ -n "${SG_APK_PRIVKEY:-}" ] || { echo "SG_APK_PRIVKEY is empty" >&2; exit 1; }

apk add --no-cache alpine-sdk >/dev/null

mkdir -p /root/.abuild
printf '%s\n' "$SG_APK_PRIVKEY" > "/root/.abuild/$KEYNAME"
chmod 600 "/root/.abuild/$KEYNAME"
cp "$HERE/keys/$KEYNAME.pub" "/root/.abuild/$KEYNAME.pub"
cp "$HERE/keys/$KEYNAME.pub" /etc/apk/keys/
echo "PACKAGER_PRIVKEY=/root/.abuild/$KEYNAME" > /root/.abuild/abuild.conf

work=$(mktemp -d)
mkdir -p "$work/shellix"
cp "$HERE/APKBUILD" "$TARBALL" "$work/shellix/"
out=$(mktemp -d)
(cd "$work/shellix" && abuild -F checksum && abuild -F -r -P "$out")

built=$(find "$out" -name APKINDEX.tar.gz | head -n 1)
[ -n "$built" ] || { echo "abuild made no repository" >&2; exit 1; }
built=$(dirname "$built")
ls "$built"/save-garage-"$VERSION"-r*.apk >/dev/null

# one noarch package and the index abuild signed: the same files serve every arch's folder
rm -rf dist/repo
for arch in $ARCHES; do
    mkdir -p "dist/repo/$arch"
    cp "$built"/*.apk "$built"/APKINDEX.tar.gz "dist/repo/$arch/"
done
cp "$HERE/keys/$KEYNAME.pub" dist/repo/
cp "$HERE/site/index.html" dist/repo/
echo "built save-garage $VERSION into dist/repo"
