# gnome-clocks-ringer

GNOME Clocks plays a single sound when a timer finishes, which is easy to miss.
**gnome-clocks-ringer** turns it into a proper alarm: it rings on repeat and shows a
notification with an **Acknowledge** button. The ringing stops when you press the
button or close the notification, or on its own after 5 minutes.

It runs quietly in the background and works with GNOME Shell as well as other
desktops (Xfce, KDE Plasma, Cinnamon, MATE, sway with mako or dunst, and so on).

## How it works

GNOME Clocks reports a finished timer with a desktop notification titled
**"Time is up!"** and the text **"Timer countdown finished"**. gnome-clocks-ringer
watches the D-Bus session bus for that notification and checks that it really came
from Clocks (`org.gnome.clocks`). When it sees one, it:

1. Plays an alarm sound over and over, with a short pause between rings.
2. Shows its own "Time is up!" notification with an **Acknowledge** button.
3. Stops ringing when you press **Acknowledge** or close the notification, or after
   the timeout (5 minutes by default) if nobody responds.

## Requirements

- Linux with a D-Bus session bus and a notification server (every mainstream desktop has both)
- GNOME Clocks
- Python 3.8 or newer, with [dbus-python](https://pypi.org/project/dbus-python/) and
  [PyGObject](https://pygobject.gnome.org/)
- One of these for sound: `paplay` (PulseAudio or PipeWire), `pw-play` (PipeWire),
  `canberra-gtk-play` or GStreamer

Install the Python dependencies from your distribution. They're usually installed
already alongside GNOME Clocks.

| Distribution | Command |
|---|---|
| Debian, Ubuntu | `sudo apt install python3-dbus python3-gi pulseaudio-utils` |
| Fedora | `sudo dnf install python3-dbus python3-gobject pulseaudio-utils` |
| Arch | `sudo pacman -S python-dbus python-gobject libpulse` |

## Installation

```bash
git clone https://github.com/aaronmc135/gnome_clocks_ringer.git
cd gnome_clocks_ringer
pipx install --system-site-packages .
```

This installs the `gnome-clocks-ringer` command into `~/.local/bin`.
`--system-site-packages` lets it use the dbus-python and PyGObject packages from
your distribution instead of compiling them.

No pipx? On distributions that allow it, `pip install --user .` does the same.
You can also skip installing and run it straight from the clone with
`python3 -m gnome_clocks_ringer`.

## Usage

```bash
gnome-clocks-ringer            # watch for finished timers
gnome-clocks-ringer --test     # ring right away, to try it out
```

| Option | Description |
|---|---|
| `-s`, `--sound FILE` | Sound file to play. Default: `alarm-clock-elapsed` from the freedesktop sound theme. |
| `-t`, `--timeout SECONDS` | Stop ringing after this long without a response. Default: `300`. |
| `-g`, `--gap SECONDS` | Pause between rings. Default: `1`. |
| `--test` | Ring once at startup, as if a timer had just finished. |
| `-v`, `--verbose` | Log every notification seen. Useful for troubleshooting. |
| `--version` | Print the version and exit. |

For example, to play your own sound with a 2-minute limit and a shorter pause:

```bash
gnome-clocks-ringer --sound ~/Music/ring.ogg --timeout 120 --gap 0.5
```

## Running it as a service

To start the ringer automatically when you log in, run it as a systemd user
service. Save this as `~/.config/systemd/user/gnome-clocks-ringer.service`:

```ini
[Unit]
Description=Ring repeatedly when a GNOME Clocks timer finishes
Documentation=https://github.com/aaronmc135/gnome_clocks_ringer
PartOf=graphical-session.target
After=graphical-session.target

[Service]
ExecStart=%h/.local/bin/gnome-clocks-ringer
Restart=on-failure
RestartSec=5

[Install]
WantedBy=graphical-session.target
```

Then enable and start it:

```bash
systemctl --user daemon-reload
systemctl --user enable --now gnome-clocks-ringer.service
```

Check that it's running and see its log:

```bash
systemctl --user status gnome-clocks-ringer.service
journalctl --user -u gnome-clocks-ringer.service -f
```

Notes:

- `%h` is your home directory. If you installed the command somewhere else, or want
  to add options, change `ExecStart`, for example
  `ExecStart=%h/.local/bin/gnome-clocks-ringer --timeout 600`.
- `graphical-session.target` starts the service with your desktop session and stops it
  when you log out. Some desktops don't activate this target. If the service never
  starts after you log in, replace both occurrences of `graphical-session.target`
  with `default.target`.

## Limitations

- **English only.** The ringer recognises the timer notification by its English title
  and text. If GNOME Clocks runs in another language, change `TIMER_TITLE` and
  `TIMER_BODY` in [`gnome_clocks_ringer/monitor.py`](gnome_clocks_ringer/monitor.py)
  to the translated strings. Run with `--verbose` to see exactly what Clocks sends.
- **Timers only.** Clocks' alarms (as opposed to timers) send a different notification
  and aren't handled.
- **Flatpak.** The Flatpak version of GNOME Clocks sends notifications through the
  desktop portal, which gnome-clocks-ringer doesn't watch yet.
- **Notification servers without buttons.** If yours can't show buttons, the
  notification appears without one and you stop the alarm by closing it.

## Credits

Written with [Claude Code](https://claude.com/claude-code), Anthropic's AI coding
assistant, running Claude Opus 5.5.

## License

[MIT](LICENSE)
