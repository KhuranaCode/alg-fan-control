# ALG Fan Control

A small, offline fan-control app for Acer Aspire Lite AL15G-52.
For Kali Linux + Xfce, BIOS **1.07.01RAC2**, bridge ABI 2.

## Install (Kali / Debian)

Get the code from this GitHub repo, then run the installer:

```sh
git clone https://github.com/KhuranaCode/alg-fan-control.git
cd alg-fan-control
sudo bash install.sh
```

No git? On the repo page click **Code > Download ZIP**, extract it, open a
terminal in the extracted folder and run `sudo bash install.sh`.

Enter your Linux user password if asked. Installation downloads Linux dependencies,
builds the driver with DKMS, sets up automatic loading and restores the saved
mode at boot. Then open **ALG Fan Control** from the app menu under System.
No terminal command is needed for normal use after setup. To start it from a
terminal instead, run `alg-fan-control`.

The installer stops on an error. Do not treat a failed install as complete.
It requires internet for apt, administrator access, matching kernel headers,
and systemd. It does not download any application code during installation.

## Fedora: untested

This was written and tested for Kali (Debian/apt). It has NOT been tested on
Fedora. `install.sh` stops on Fedora because it needs `apt-get`. The Python app
(`app.py`, `sensors.py`, `fan-helper.py`) is distro independent, but these
parts need changes and are unverified:

- Packages: `sudo dnf install python3 python3-tkinter polkit dkms gcc make kernel-devel kernel-headers`
- DKMS driver build (`driver/`) against Fedora's kernel. Fedora kernels are
  newer, so the driver may fail to compile.
- Secure Boot: if enabled on Fedora, the unsigned module will not load. Turn it
  off in BIOS or sign the module.
- The install paths and `alg-fan-restore.service` should work on systemd, but
  check `systemctl status alg-fan-restore.service` after setup.

Only the AL15G-52 with BIOS 1.07.01RAC2 is supported. Check with
`sudo dmidecode -s bios-version`.

## Use

- **Auto**: the firmware manages cooling. The boost slider adds 0-100% of
  the firmware's offset range. Click **Apply boost** to apply and save it.
- **Max cooling**: selects the firmware's maximum mode. It cannot exceed the
  firmware limit. The boost slider is disabled in Max.
- CPU temperature, GPU temperature and CPU fan RPM refresh every 2 seconds.
  `N/A` means unavailable or invalid data, not a zero reading. A stopped fan
  is shown as 0 RPM only if that is what firmware reports.
- Every successful change is saved for the next startup. The first install
  preserves your current Auto/Max mode and boost rather than choosing a new
  one. Closing the app does not switch modes. Startup text is saved intent;
  the mode and telemetry above it are the current firmware readings.
- You may be asked for an administrator password when changing settings.
  Approval is temporarily cached by PolicyKit. This is not password-free fan
  access. Never launch the entire GUI with sudo.
- It does not alter keyboard lights, fan curves, voltage, firmware, or other
  hardware controls. Use only one fan-control app at a time.

## Safety and limits

This is an unofficial interface to the community driver already tested on the
author's laptop, not an Acer-supported utility. The app and boot service have been tested
with simulated sysfs data, not executed on a physical laptop here. The first
real run should confirm readings, Auto, Max and boot restore on your machine.
Keep normal firmware thermal protections enabled; do not block cooling vents.

DKMS is set up to rebuild the driver for normal kernel updates, and the kernel
header metapackage is installed. A future kernel API change, missing headers,
Secure Boot module-signing requirement, or BIOS update can still stop it.
The installer and helper reject other BIOS versions. No app can promise to
survive every future update without maintenance. Suspend/resume reapplication
is not installed; if firmware resets settings after sleep, reopen the app and
select the desired mode.

If the driver disappears, the UI shows `N/A` and disables controls instead of
showing old readings as live. The app itself never makes network calls.

## Files and permissions

- `app.py`: normal-user Tkinter GUI, with non-blocking approval handling.
- `sensors.py`: read-only telemetry decoding.
- `fan-helper.py`: small privileged helper; only Auto/Max and boost commands.
- `install.sh`: dependency install, driver setup, launcher and boot service.
- `driver/`: pinned GPL-2.0-only module sources, Kbuild and DKMS configuration.
- `org.algfan.control.policy`: admin approval required from an active session.
- `alg-fan-restore.service`: loads the module and restores saved settings at boot.
- `launcher.sh`, `alg-fan-control.desktop`, `icon.svg`: menu integration.
- `test_app.py`: offline unit tests, requiring no hardware or root.
- `LICENSE`, `SOURCES.md`: GPL v2 license and upstream attribution.

Installed code: `/usr/local/lib/alg-fan-control/`, owned by root.
Launcher: `/usr/local/bin/alg-fan-control`.
Saved state: `/var/lib/alg-fan-control/state.json`, owned by root.
Only the helper and boot service write fan sysfs files. No world-writable
sysfs permissions, passwordless sudo rule, or root GUI is installed.

The driver is registered with DKMS as `acer-al15g52/1.0.0`.
The DKMS configuration requests `/extra`; Debian/Kali may use its managed
`updates/dkms` directory instead. Module loading is by name, not a fixed file.
An already-loaded copy is left running until reboot.

## Optional developer checks

```sh
python3 -m unittest -v test_app.py
bash -n install.sh
```

To inspect a boot failure, run `systemctl status alg-fan-restore.service`.
A failed startup restore does not mean the saved setting was applied.

## Remove the app (optional)

If you want normal firmware Auto cooling, choose Auto with boost 0 and apply it
before removal. Uninstalling does not forcibly unload a running hardware driver.

```sh
sudo systemctl disable --now alg-fan-restore.service
sudo rm -f /etc/systemd/system/alg-fan-restore.service /etc/modules-load.d/alg-fan-control.conf
sudo rm -f /usr/share/polkit-1/actions/org.algfan.control.policy /usr/share/applications/alg-fan-control.desktop /usr/local/bin/alg-fan-control
sudo rm -rf /usr/local/lib/alg-fan-control /var/lib/alg-fan-control
sudo dkms remove -m acer-al15g52 -v 1.0.0 --all
sudo rm -rf /usr/src/acer-al15g52-1.0.0
sudo systemctl daemon-reload
```

This leaves your separate original driver checkout untouched. If you installed a
separate module before this app, its files and modules-load entries are not
removed by these instructions.
