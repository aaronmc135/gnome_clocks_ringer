"""Show a notification with an Acknowledge button and report when it's answered."""

import logging

import dbus

log = logging.getLogger(__name__)

BUS_NAME = "org.freedesktop.Notifications"
PATH = "/org/freedesktop/Notifications"
IFACE = "org.freedesktop.Notifications"

URGENCY_CRITICAL = dbus.Byte(2)
NEVER_EXPIRE = 0


class AckNotification:
    """One notification at a time; on_answered(how) fires when the user responds.

    Clicking Acknowledge and closing the notification count as the same answer.
    """

    def __init__(self, on_answered):
        self.on_answered = on_answered
        self._id = None
        # Separate from the monitor connection, which can't send messages.
        self.bus = dbus.SessionBus(private=True)
        # Proxy without introspection, so this works even if no notification
        # server is running yet (e.g. when started early at login).
        self.iface = dbus.Interface(
            self.bus.get_object(BUS_NAME, PATH, introspect=False), IFACE)
        self.bus.add_signal_receiver(self._on_action, "ActionInvoked", IFACE, path=PATH)
        self.bus.add_signal_receiver(self._on_closed, "NotificationClosed", IFACE, path=PATH)

    def supports_actions(self):
        """Ask the notification server, each time, whether it can show buttons."""
        try:
            return "actions" in [str(c) for c in self.iface.GetCapabilities()]
        except dbus.DBusException as e:
            log.warning("Couldn't query notification server: %s", e)
            return False

    def show(self, summary, body, with_button=True):
        actions = ["ack", "Acknowledge"] if with_button else []
        try:
            self._id = int(self.iface.Notify(
                "GNOME Clocks Ringer", 0, "alarm-symbolic", summary, body,
                actions, {"urgency": URGENCY_CRITICAL}, NEVER_EXPIRE,
                # Explicit, since the proxy isn't introspected.
                signature="susssasa{sv}i",
            ))
        except dbus.DBusException as e:
            log.warning("Couldn't show notification: %s", e)
            self._id = None

    def close(self):
        nid, self._id = self._id, None
        if nid is not None:
            try:
                self.iface.CloseNotification(dbus.UInt32(nid))
            except dbus.DBusException:
                pass  # already gone

    def _on_action(self, nid, _action_key):
        if self._id is not None and int(nid) == self._id:
            self.on_answered("acknowledged")

    def _on_closed(self, nid, _reason):
        if self._id is not None and int(nid) == self._id:
            self.on_answered("dismissed")
