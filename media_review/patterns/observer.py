from abc import ABC, abstractmethod

class Observer(ABC):
    @abstractmethod
    def update(self, event): ...

class ReviewNotifier(Observer):
    """Observer writes durable CLI notifications for users who favorited the media."""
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
            event_type=event["event_type"]
        )

    # def update(self, event):
    #     self.repository.notify_favoriters(
    #         media_id=event["media_id"],
    #         review_id=event["review_id"],
    #         reviewer_id=event["reviewer_id"],
    #         media_title=event["media_title"],
    #         reviewer_username=event["reviewer_username"],
    #         rating=event["rating"],
    #         comment=event["comment"]
    #     )
    # def update(self, event):
    #     self.repository.notify_favoriters(event["media_id"], event["review_id"],
    #                                       event["reviewer_id"], event["media_title"])

class ReviewEvent:
    def __init__(self):
        self._observers = []

    def subscribe(self, observer):
        self._observers.append(observer)

    def publish(self, event):
        for observer in tuple(self._observers):
            observer.update(event)
