# Flashing from the Radxa X2L (plan, 2026-12-03)

Owner, 2026-12-03: flash from the Radxa X2L (Windows 10) so the laptop isn't tethered for 20..25 minutes; Claude
flashes through a script, **asking the owner each time** (unless the owner says not to for a session). HX Edit is not
needed on the X2L at all. Then record one flash with USBPcap to study a command-line flasher (e.g. on a Raspberry Pi).
Status: **plan only.** Nothing installed or written yet; the "never flash" rule in CLAUDE.md stands until the script
exists and the owner confirms the new wording.

## Owner: setting up the X2L (once)

1. Windows 10 up to date; a power plan that never sleeps; the user account **signs in automatically** after a reboot
   (the Updater is a desktop program, so a logged-in desktop has to exist for the script to drive it).
2. Install the **Line 6 Updater** (and the Helix driver it needs). Flash **GK31** once by hand on the X2L in Offline
   Mode to prove the X2L can flash.
3. **OpenSSH Server**: Settings > Apps > Optional features > add "OpenSSH Server"; service `sshd` set to start
   automatically. Put the laptop's **public key** in the account's `authorized_keys` (for an administrator account:
   `C:\ProgramData\ssh\administrators_authorized_keys`). Key login only: Claude never types passwords.
4. Tell Claude the X2L's network name or address and the account name (goes in the laptop's `~/.ssh/config` as
   `radxa`).
5. Install **Python 3** (python.org, "add to PATH"). Claude installs `pywinauto` over SSH.
6. Later, for the recording: **Wireshark with USBPcap** (needs an administrator install and a reboot).

## Claude: the script (after setup)

- Copy the .hxf to the X2L (`scp`), check its **MD5** there against the build log. Builds stay on the owner's own
  machines.
- **Ask the owner** in chat: file, MD5, what it is, recovery build. Flash only on a yes for that build.
- Run the Updater automation as a scheduled task in the logged-in desktop session (a program started over SSH can't
  see or click the desktop): Offline Mode, choose the file, start, wait for the end, read the result text.
  First: dump the Updater's window structure once to write the automation against (no blind clicking).
- Afterwards, watch USB: the unit re-enumerates after a flash. Normal Helix device = booted; the update-mode device
  (the "Boot Failure, Entered Update Mode" screen) or nothing within a time limit = failed. The exact USB IDs of
  each come from the first recording.
- Report: flashed / failed, how long, what the unit came back as. A failed boot still needs the owner at the unit
  only if update mode isn't entered by itself; otherwise the recovery build can be flashed the same way (asking
  first).

## Recording a flash (then the CLI idea)

Record the USB traffic of one complete flash (GK31, known good) with USBPcap, plus the unit entering and leaving update
mode. Decode offline: how update mode is entered, how the .hxf is split and sent, checksums / acknowledgements, the
finish. Only then decide on a `pyusb` flasher. Rules for it: it sends only what the Updater sends and **never writes
the bootloader**; first test with a known-good build and the Updater ready as the fallback.
