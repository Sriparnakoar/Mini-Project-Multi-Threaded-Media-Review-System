import logging
from abc import ABC, abstractmethod

logger = logging.getLogger(__name__)


class Observer(ABC):
    @abstractmethod
    def update(self, event):
        raise NotImplementedError


class ReviewNotifier(Observer):
    """Observer writes durable CLI notifications for media favorites."""

    def __init__(self, notification_repository):
        self.repository = notification_repository

    def update(self, event):
        self.repository.notify_favoriters(
            media_id=event["media_id"],
            review_id=event["review_id"],
            reviewer_id=event["reviewer_id"],
            media_title=event["media_title"],
            reviewer_username=event["reviewer_username"],
            rating=event["rating"],
            comment=event["comment"],
            event_type=event.get("event_type", "new"),
        )


class ReviewEvent:
    def __init__(self):
        self._observers = []

    def subscribe(self, observer):
        if observer not in self._observers:
            self._observers.append(observer)

    def publish(self, event):
        # A notification failure must not roll back or misreport a review that
        # has already committed. Log it so the operational issue is visible.
        for observer in tuple(self._observers):
            try:
                observer.update(event)
            except Exception:
                logger.exception(
                    "Review observer failed for review_id=%s",
                    event.get("review_id"),
                )
