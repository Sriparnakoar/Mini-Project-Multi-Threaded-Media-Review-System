from media_review.repositories.review_repository import ReviewRepository
from media_review.repositories.media_repository import MediaRepository
from media_review.repositories.notification_repository import NotificationRepository
from media_review.patterns.observer import ReviewEvent, ReviewNotifier
from media_review.cache.factory import build_cache
from media_review.config import settings

class ReviewService:
    def __init__(self, reviews=None, media=None, cache=None, events=None):
        self.reviews = reviews or ReviewRepository()
        self.media = media or MediaRepository()
        self.cache = cache or build_cache()
        self.events = events or ReviewEvent()
        self.events.subscribe(ReviewNotifier(NotificationRepository()))

    def add_review(self, user_id, media_id, rating, comment):
        try:
            rating = float(rating)
        except (TypeError, ValueError):
            raise ValueError("Rating must be a number between 0 and 5.")

        if not 0 <= rating <= 5:
            raise ValueError("Rating must be between 0 and 5.")

        if not isinstance(comment, str) or not comment.strip() or len(comment.strip()) > 2000:
            raise ValueError("Comment must contain 1-2000 characters.")

        if not self.media.exists(media_id):
            raise ValueError(f"Media ID {media_id} does not exist.")

        # Insert a new review or update an existing review.
        result = self.reviews.add_or_update(
            user_id,
            media_id,
            rating,
            comment.strip()
        )

        # Invalidate cached reviews.
        self.cache.delete(f"reviews:{media_id}")

        # Identify the review operation.
        event_type = (
            "updated" if result["was_updated"] else "new"
        )
        self.events.publish({
            "media_id": media_id,
            "review_id": result["review_id"],
            "reviewer_id": user_id,
            "media_title": result["media_title"],
            "reviewer_username": result["reviewer_username"],
            "rating": rating,
            "comment": comment.strip(),
            "event_type": (
                "updated" if result["was_updated"] else "new"
            )
        })
        # Notify observers.
        # self.events.publish({
        #     "media_id": media_id,
        #     "review_id": result["review_id"],
        #     "reviewer_id": user_id,
        #     "media_title": result["media_title"],
        #     "reviewer_username": result["reviewer_username"],
        #     "event_type": event_type
        # })

        return result

    # def add_review(self, user_id, media_id, rating, comment):
    #     try:
    #         rating = float(rating)
    #     except (TypeError, ValueError):
    #         raise ValueError("Rating must be a number between 0 and 5.")
    #     if not 0 <= rating <= 5:
    #         raise ValueError("Rating must be between 0 and 5.")
    #     if not isinstance(comment, str) or not comment.strip() or len(comment.strip()) > 2000:
    #         raise ValueError("Comment must contain 1-2000 characters.")
    #     if not self.media.exists(media_id):
    #         raise ValueError(f"Media ID {media_id} does not exist.")
    #     result = self.reviews.add_or_update(user_id, media_id, rating, comment.strip())
    #     self.cache.delete(f"reviews:{media_id}")
    #     self.events.publish({
    #                 "media_id": media_id,
    #                 "review_id": result["review_id"],
    #                 "reviewer_id": user_id,
    #                 "media_title": result["media_title"],
    #                 "reviewer_username": result["reviewer_username"],
    #                 "rating": result["rating"],
    #                 "comment": result["comment"]
    #             })
    #     return result

    def get_reviews(self, media_id):
        key = f"reviews:{media_id}"
        cached = self.cache.get(key)
        if cached is not None:
            return cached
        data = self.reviews.reviews_for_media(media_id)
        self.cache.set(key, data, settings.cache_ttl_seconds)
        return data
