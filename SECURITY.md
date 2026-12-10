# Security

Save Garage iOS is a modified version of Save Garage, not the official one. Report problems with it here, not to
Save Garage's own maintainer.

## Reporting a problem

Please don't open a public issue for a security problem. Report it privately with
[Report a vulnerability](https://github.com/jasjudge/save-garage-ios/security/advisories/new) on this repository.

Say what you found, which version, and how to reproduce it.

## What counts

Save Garage iOS runs on your own iPhone or iPad in Shellix, and the PS5 talks to it over your home network. A security
problem is, for example:

- a way for a device outside your Wi-Fi, or one on it when `--local-only` is on, to reach the app's pages, its files or
  the saves it holds;
- the app sending a save, an account ID or a sign-in anywhere it shouldn't;
- a crafted save or zip that makes the app write outside its own folders.

## Versions

Only the latest release gets security fixes. Update with `apk upgrade save-garage-ios`.

## Downloads

Get Save Garage iOS only from [shellix-repo](https://jasjudge.github.io/shellix-repo) or the
[releases on this repository](https://github.com/jasjudge/save-garage-ios/releases).
