# Modifications

Save Garage iOS is a modified version of Save Garage, not the official one, and isn't made, checked or supported by
NotHGM.

Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)

It was modified by jasjudge, starting in December 2026, from Save Garage 1.56.0 (upstream commit `1ce831e`), to run on
iPhone and iPad inside Shellix. This file lists what changed, as section 5(a) of the GNU GPL v3 asks. Every changed file
from upstream also says so at its top. The full history is in this repository's commits.

## December 2026

- **Shellix support** (`engine/app.py`, `vendor/poc/dt_pair.py`, `vendor/poc/dt_discovery.py`): on Shellix, Save Garage
  iOS doesn't search the network for the PS5. It uses the address the player types, binds the PS5 ports on the
  wildcard address, and announces itself to the PS5 by unicast for pairing and sending back, because iOS doesn't let
  Shellix send or receive broadcasts. A discovery probe works when broadcasts are refused. Data goes in the folder the
  launcher gives, and there are no update checks, because `apk upgrade` updates it.
- **Opening the editor from another device** (`engine/app.py`): the page can also be opened on the device's Wi-Fi
  address, from that Wi-Fi network only.
- **Connections the browser closed** (`engine/app.py`): ignored quietly instead of printing a traceback.
- **Control-C** (`engine/app.py`): stops the service quietly, without a traceback.
- **The launcher** (`packaging/shellix/save-garage-ios`, new): asks for the PS5's IP address, checks the PS5 and the
  ports, turns on Shellix's keepalive, and starts the editor.
- **Name and notices** (`ui/index.html`, `ui/app.js`, `README.md`): the page title, footer and Credits say it is a
  modified version and give the line above. Save Garage's Discord links and requests for tips are turned off, so the
  app doesn't suggest that NotHGM supports it.
- **New icon and wordmark** (`ui/art/icon.svg`, `ui/art/wordmark.svg`, `assets/icon*`, `assets/banner.png`,
  `assets/banner.html`, `CREDITS.md`): Save Garage iOS has its own icon (a phone with a palm and two-way arrows) and
  wordmark, as NOTICE asks of a modified version. The README banner keeps Rockstar's GTA VI artwork, credited as before.
- **README pictures** (`assets/screens`): new screenshots from Save Garage iOS on an iPhone, with private details
  blurred. Pictures of Save Garage on a computer, which show its logo, are removed.
- **Repository files** (`README.md`, `SECURITY.md`, `CONTRIBUTING.md`, `CITATION.cff`, `.github/`): point to this
  repository instead of upstream's site, Discord and support page. `.github/FUNDING.yml` is removed.
- **Tests** (`tests/test_shellix.py`, new; `tests/test_garlicload_156.py`): cover the changes above.

## December 2026: updated to Save Garage 1.62.0

- **Merged Save Garage 1.62.0** (upstream commit `d076710`) into this version, with the changes above kept.
- **Pairing announce** (`engine/app.py`, `vendor/poc/dt_pair.py`): Save Garage 1.62.0 has its own way for the pairing
  listener to announce itself to the PS5. This version now uses it, and turns it on for Shellix (`DT_ANNOUNCE`), in
  place of its own `announce()`.
- **Name and notices** (`ui/index.html`, `ui/app.js`): the Join Discord and Get VIP buttons, the Discord page's entries
  in Find a feature, and the Get VIP and support links added since 1.56.0 are turned off too.
- **README pictures** (`assets/screens`): the new pictures of Save Garage on a computer are left out.
- **README** (`README.md`): updated for 1.62.0, without the parts that only apply to a computer.
- **Your own PS5 with the key file** (`engine/app.py`, `ui/app.js`, `ui/i18n/*.json`): Save Garage lets a jailbroken
  PS5 of the user's own decrypt and encrypt saves only in official downloads. Save Garage iOS lets it do so whenever
  the key file is there (Other platforms, Download the key file), so GarlicSaves isn't needed then. Save Garage's
  official key and services are not used. The page's note about it says so, in every language.
- **Local encryption in the launcher** (`packaging/shellix/save-garage-ios`): `--local-encryption`,
  `--encryption-ps5 IP` and `--no-local-encryption` set the jailbroken PS5 that decrypts and encrypts saves, get the key
  file and check the PS5's helper before Save Garage iOS starts.
- **Closed connections** (`engine/app.py`): now set on Save Garage's own server (`quiet_handle_error`) instead of a
  server class of its own, so the start-up code stays as Save Garage has it. `tests/test_garlicload_156.py` is Save Garage's
  own again.
- **Tests** (`tests/test_shellix.py`, `tests/test_own_ps5_156.py`, `tests/test_supportvip_160.py`,
  `tests/test_customroles_164.py`, `tests/test_xbox_cloud.py`): follow the new pairing announce, the key file change and
  the launcher's local encryption options; the Support, VIP and custom role tests skip while those buttons are hidden,
  and the Xbox cloud README test skips on this README.
