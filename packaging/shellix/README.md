# Shellix package

This folder makes the `save-garage` apk for Shellix (Alpine Linux on iPhone and iPad), and the package repository users
add with `apk`.

| File | What it is |
| --- | --- |
| `save-garage` | The launcher, installed as `/usr/bin/save-garage`. It asks for the PS5's IP, checks the PS5 and the ports, turns on keepalive, and starts `engine/main.py`. |
| `APKBUILD` | The package. It's noarch: Python only, with `python3 py3-cryptography py3-psutil curl` from Alpine. `pkgver` must match `VERSION` in `engine/app.py`. |
| `build-repo.sh` | Builds and signs the apk, and lays out the repository in `dist/repo` (`aarch64/`, `x86_64/`, `armv7/`). |
| `keys/save-garage.rsa.pub` | The public key users install in `/etc/apk/keys`. |
| `site/index.html` | The repository's landing page. |

## What's different on Shellix

The engine turns this on when `/proc/ish` exists, or when `SAVEGARAGE_SHELLIX=1` is set (the launcher sets it):

- It never searches for the PS5. `discover()` asks only the PS5 in `SAVEGARAGE_PS5_IP` and the one used last.
- Pairing (`vendor/poc/dt_pair.py`) binds TCP 1004 on the wildcard address and announces itself to the PS5 by unicast
  (`announce()`), because the PS5's search broadcast never reaches an iOS app.
- A send-back sets `DT_CONSOLE_IP` as on macOS, so `dt_source.py` announces itself by unicast too.
- Data goes in `SAVEGARAGE_DATA`, which is `~/.local/share/SaveGarage`.
- There are no automatic update checks, because `apk upgrade` updates it.

## Publishing

The package repository is a separate repo, [jasjudge/shellix-repo](https://github.com/jasjudge/shellix-repo). Its
workflow checks out this repo, runs `build-repo.sh` and publishes `dist/repo` on its GitHub Pages
(https://jasjudge.github.io/shellix-repo). It signs with its secret `SG_APK_PRIVKEY`, the private key for
`keys/save-garage.rsa.pub`.

For a new version, change `pkgver` (and reset `pkgrel=0`) along with `VERSION` in `engine/app.py`. For a change to the
package alone, raise `pkgrel`.

To build by hand with Docker:

```sh
v=$(sed -n 's/^pkgver=//p' packaging/shellix/APKBUILD)
mkdir -p dist && git archive --prefix="save-garage-$v/" -o "dist/save-garage-$v.tar.gz" HEAD
docker run --rm -v "$PWD:/src" -w /src -e SG_APK_PRIVKEY="$(cat path/to/save-garage.rsa)" alpine:3.25 \
    sh packaging/shellix/build-repo.sh
```
