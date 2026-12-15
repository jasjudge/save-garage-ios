# Shellix

`save-garage-ios` is the launcher for Shellix (Alpine Linux on iPhone and iPad), installed as `/usr/bin/save-garage-ios`. It
asks for the PS5's IP address, checks that the PS5 answers and that the ports are free, turns on keepalive, and starts
`engine/main.py` from `/usr/share/save-garage-ios`.

The package is built and published by [jasjudge/shellix-repo](https://github.com/jasjudge/shellix-repo)
(`packages/save-garage-ios/APKBUILD`). That file pins the commit of this repo it builds, so to release a change, update
`_commit` there, and `pkgver` when `VERSION` in `engine/app.py` changes.

## What's different on Shellix

The engine turns this on when `/proc/ish` exists, or when `SAVEGARAGE_SHELLIX=1` is set (the launcher sets it):

- It never searches for the PS5. `discover()` asks only the PS5 in `SAVEGARAGE_PS5_IP` and the one used last.
- Pairing (`vendor/poc/dt_pair.py`) binds TCP 1004 on the wildcard address and announces itself to the PS5 by unicast
  (`announce()`), because the PS5's search broadcast never reaches an iOS app.
- A send-back sets `DT_CONSOLE_IP` as on macOS, so `dt_source.py` announces itself by unicast too.
- Data goes in `SAVEGARAGE_DATA`, which is `~/.local/share/save-garage-ios`. The launcher moves an old
  `~/.local/share/SaveGarage` there the first time (the package was called `save-garage` until 1.56.0-r1).
- The editor opens on `http://127.0.0.1:7283`, and also on the device's Wi-Fi address (the one that reaches the PS5) for
  a browser on another device. The launcher listens on `0.0.0.0`, allows only `127.0.0.0/8` and that Wi-Fi's /24, and
  passes the address in `SAVEGARAGE_LAN_HOSTS` so the engine's host check accepts it. Opening local files, backups and
  the Xbox features still works only on the device itself. `save-garage-ios --local-only` turns this off.
- There are no automatic update checks, because `apk upgrade` updates it.
- `--local-encryption` / `--encryption-ps5 IP` write the page's own worker setting into `config.json`
  (`"worker": {"mode": "local", "host": IP, "keyPort": 9022, "jobPort": 9023, "use": "first"}`, mode 600, the rest of
  the file kept), download the key file into `xbox/keys.json` when it is missing (the engine's `xboxsave` checks it),
  and run the engine's `localworker.diagnose` on the helper before starting. `--no-local-encryption` removes the
  setting and keeps the address as `workerLast`, as the page does. With the key file, the engine lets the user's own
  PS5 do the save crypto in this version without an official build's token.

## Running it from a checkout

```sh
apk add python3 py3-cryptography py3-psutil curl
SAVEGARAGE_HOME="$PWD" python3 packaging/shellix/save-garage-ios
```
