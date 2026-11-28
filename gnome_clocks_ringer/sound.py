"""Find a sound file and play it on repeat, using whatever player is available."""

import logging
import os
import shutil

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib

log = logging.getLogger(__name__)

SOUND_EXTENSIONS = (".oga", ".ogg", ".wav")


def find_theme_sound(name, theme="freedesktop"):
    """Look up a sound by name in the XDG sound theme directories."""
    data_home = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    data_dirs = (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")
    for base in [data_home, *data_dirs]:
        for subdir in ("stereo", ""):
            for ext in SOUND_EXTENSIONS:
                path = os.path.join(base, "sounds", theme, subdir, name + ext)
                if os.path.isfile(path):
                    return path
    return None


class _CommandPlayer:
    """Plays a file once with an external command (paplay, pw-play, ...)."""

    def __init__(self, argv_prefix):
        self.argv_prefix = argv_prefix
        self.name = argv_prefix[0]
        self._proc = None

    def play(self, path, on_done):
        proc = Gio.Subprocess.new(
            self.argv_prefix + [path],
            Gio.SubprocessFlags.STDOUT_SILENCE | Gio.SubprocessFlags.STDERR_SILENCE,
        )
        self._proc = proc

        def finished(p, result):
            try:
                p.wait_finish(result)
            except GLib.Error:
                pass
            if self._proc is p:  # not stopped in the meantime
                self._proc = None
                on_done(p.get_if_exited() and p.get_exit_status() == 0)

        proc.wait_async(None, finished)

    def stop(self):
        proc, self._proc = self._proc, None
        if proc:
            proc.force_exit()


class _GstPlayer:
    """Plays a file once with GStreamer, for systems without a CLI player."""

    name = "gstreamer"

    def __init__(self):
        gi.require_version("Gst", "1.0")
        from gi.repository import Gst

        Gst.init(None)
        self.Gst = Gst
        self._pipe = None

    def play(self, path, on_done):
        Gst = self.Gst
        pipe = Gst.ElementFactory.make("playbin", None)
        pipe.set_property("uri", GLib.filename_to_uri(path, None))
        bus = pipe.get_bus()
        bus.add_signal_watch()

        def on_message(_bus, msg):
            if self._pipe is pipe and msg.type in (Gst.MessageType.EOS, Gst.MessageType.ERROR):
                self.stop()
                on_done(msg.type == Gst.MessageType.EOS)

        bus.connect("message", on_message)
        self._pipe = pipe
        pipe.set_state(Gst.State.PLAYING)

    def stop(self):
        pipe, self._pipe = self._pipe, None
        if pipe:
            pipe.get_bus().remove_signal_watch()
            pipe.set_state(self.Gst.State.NULL)


def make_player():
    """Pick the first available player: PulseAudio, PipeWire, libcanberra, GStreamer."""
    for argv in (["paplay"], ["pw-play"], ["canberra-gtk-play", "-f"]):
        if shutil.which(argv[0]):
            return _CommandPlayer(argv)
    try:
        return _GstPlayer()
    except (ImportError, ValueError):
        return None


class Ringer:
    """Plays a sound over and over, with a short pause between rings, until stopped."""

    def __init__(self, sound_path, gap_seconds=1.0):
        self.sound_path = sound_path
        self.gap_ms = int(gap_seconds * 1000)
        self.player = make_player()
        self.active = False
        self._timer_id = None
        self._warned = False
        if self.player is None:
            log.warning("No audio player found (paplay, pw-play, canberra-gtk-play "
                        "or GStreamer); alarms will be silent")
        elif sound_path is None:
            log.warning("No sound file found; alarms will be silent")
        else:
            log.debug("Using %s to play %s", self.player.name, sound_path)

    def start(self):
        if self.active:
            return
        self.active = True
        self._ring()

    def stop(self):
        self.active = False
        if self._timer_id is not None:
            GLib.source_remove(self._timer_id)
            self._timer_id = None
        if self.player:
            self.player.stop()

    def _ring(self):
        self._timer_id = None
        if self.active and self.player and self.sound_path:
            self.player.play(self.sound_path, self._finished)
        return False

    def _finished(self, ok):
        if not ok and not self._warned:
            log.warning("%s failed to play %s", self.player.name, self.sound_path)
            self._warned = True
        if self.active:
            self._timer_id = GLib.timeout_add(self.gap_ms, self._ring)
