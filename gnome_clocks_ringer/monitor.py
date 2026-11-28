"""Watch the D-Bus session bus for GNOME Clocks' "timer finished" notification."""

import logging

import dbus
from gi.repository import GLib

log = logging.getLogger(__name__)

CLOCKS_APP_ID = "org.gnome.clocks"
TIMER_TITLE = "Time is up!"
TIMER_BODY = "Timer countdown finished"

# GLib's GNotification picks one of these backends depending on the session:
#   - org.freedesktop.Notifications  (other desktops, e.g. Xfce, KDE, sway + mako/dunst)
#   - org.gtk.Notifications          (when GNOME Shell is running)
MATCH_RULES = [
    "type='method_call',interface='org.freedesktop.Notifications',member='Notify'",
    "type='method_call',interface='org.gtk.Notifications',member='AddNotification'",
]


def _parse(msg):
    """Return (app_id, title, body) for a notification message, or None."""
    args = msg.get_args_list()
    iface, member = msg.get_interface(), msg.get_member()

    if iface == "org.freedesktop.Notifications" and member == "Notify":
        # (app_name, replaces_id, app_icon, summary, body, actions, hints, timeout)
        if len(args) < 7:
            return None
        hints = args[6]
        return str(hints.get("desktop-entry", "")), str(args[3]), str(args[4])

    if iface == "org.gtk.Notifications" and member == "AddNotification":
        # (app_id, notification_id, {title, body, ...})
        if len(args) < 3:
            return None
        data = args[2]
        return str(args[0]), str(data.get("title", "")), str(data.get("body", ""))

    return None


def is_timer_finished(app_id, title, body):
    return app_id == CLOCKS_APP_ID and title == TIMER_TITLE and body == TIMER_BODY


def start_watching(on_timer_finished):
    """Call on_timer_finished() each time a Clocks timer ends.

    Needs a running GLib main loop and DBusGMainLoop set as the default.
    Returns the monitor connection; keep a reference to it.
    """
    # Private: once this becomes a monitor it can't be shared with code that sends.
    bus = dbus.SessionBus(private=True)

    # Since D-Bus 1.9, eavesdropping on other clients' method calls requires
    # turning this connection into a monitor. It can't send messages afterwards.
    bus.call_blocking(
        "org.freedesktop.DBus",
        "/org/freedesktop/DBus",
        "org.freedesktop.DBus.Monitoring",
        "BecomeMonitor",
        "asu",
        (MATCH_RULES, dbus.UInt32(0)),
    )

    def message_filter(_bus, msg):
        if msg.get_type() == 1:  # DBUS_MESSAGE_TYPE_METHOD_CALL
            parsed = _parse(msg)
            if parsed:
                log.debug("notification: app=%r title=%r body=%r", *parsed)
                if is_timer_finished(*parsed):
                    # Run outside the filter so a slow callback can't stall the bus.
                    GLib.idle_add(lambda: (on_timer_finished(), False)[1])

    bus.add_message_filter(message_filter)
    log.info("Watching for GNOME Clocks timer notifications...")
    return bus
