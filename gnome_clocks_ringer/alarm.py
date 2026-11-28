"""Ring until the user acknowledges the notification, or give up after a timeout."""

import logging

from gi.repository import GLib

from .notifier import AckNotification
from .sound import Ringer

log = logging.getLogger(__name__)


class Alarm:
    def __init__(self, sound_path, give_up_seconds=300, gap_seconds=1.0):
        self.give_up_seconds = give_up_seconds
        self.ringer = Ringer(sound_path, gap_seconds)
        self.notification = AckNotification(self._on_answered)
        self.active = False
        self._give_up_id = None

    def trigger(self):
        if self.active:
            log.info("Another timer finished while ringing; restarting the %ds limit",
                     self.give_up_seconds)
            self._restart_give_up_timer()
            return
        log.info("Timer finished: ringing")
        self.active = True
        has_button = self.notification.supports_actions()
        if has_button:
            body = "Press Acknowledge to stop the alarm."
        else:
            log.info("Notification server has no buttons; close the notification to stop the alarm")
            body = "Close this notification to stop the alarm."
        self.notification.show("Time is up!", body, with_button=has_button)
        self.ringer.start()
        self._restart_give_up_timer()

    def stop(self):
        if not self.active:
            return
        self.active = False
        self.ringer.stop()
        if self._give_up_id is not None:
            GLib.source_remove(self._give_up_id)
            self._give_up_id = None
        self.notification.close()

    def _restart_give_up_timer(self):
        if self._give_up_id is not None:
            GLib.source_remove(self._give_up_id)
        self._give_up_id = GLib.timeout_add_seconds(self.give_up_seconds, self._give_up)

    def _on_answered(self, how):
        log.info("Alarm %s by user", how)
        self.stop()

    def _give_up(self):
        self._give_up_id = None
        log.info("No response after %ds; stopping alarm", self.give_up_seconds)
        self.stop()
        return False
