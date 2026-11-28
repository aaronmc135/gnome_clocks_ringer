"""Command-line entry point."""

import argparse
import logging
import os
import signal
import sys

from dbus.mainloop.glib import DBusGMainLoop
from gi.repository import GLib

from . import __version__
from .alarm import Alarm
from .monitor import start_watching
from .sound import find_theme_sound


def main():
    parser = argparse.ArgumentParser(
        prog="gnome-clocks-ringer",
        description="Ring repeatedly when a GNOME Clocks timer finishes.")
    parser.add_argument("-s", "--sound", metavar="FILE",
                        help="sound file to play (default: the sound theme's alarm-clock-elapsed)")
    parser.add_argument("-t", "--timeout", type=int, default=300, metavar="SECONDS",
                        help="stop ringing after this long without a response (default: 300)")
    parser.add_argument("-g", "--gap", type=float, default=1.0, metavar="SECONDS",
                        help="pause between rings (default: 1)")
    parser.add_argument("--test", action="store_true",
                        help="ring once at startup, as if a timer had just finished")
    parser.add_argument("-v", "--verbose", action="store_true",
                        help="log every notification seen")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = parser.parse_args()
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")

    if args.sound:
        if not os.path.isfile(args.sound):
            parser.error(f"sound file not found: {args.sound}")
        sound = args.sound
    else:
        sound = find_theme_sound("alarm-clock-elapsed") or find_theme_sound("bell")

    DBusGMainLoop(set_as_default=True)
    loop = GLib.MainLoop()
    alarm = Alarm(sound, give_up_seconds=args.timeout, gap_seconds=args.gap)
    monitor_bus = start_watching(alarm.trigger)  # noqa: F841 (keep connection alive)

    def quit_(*_):
        alarm.stop()
        loop.quit()
        return GLib.SOURCE_REMOVE

    for sig in (signal.SIGINT, signal.SIGTERM):
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, sig, quit_)

    if args.test:
        GLib.idle_add(lambda: (alarm.trigger(), False)[1])

    loop.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
