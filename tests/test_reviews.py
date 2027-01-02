
import pytest

from media_review.services.review_service import ReviewService
from media_review.repositories.review_repository import ReviewRepository
from media_review.cache.memory_cache import TTLMemoryCache


def test_add_review(app_env, user, media):
    service = ReviewService(cache=TTLMemoryCache())

    result = service.add_review(
        user, media, 5, "Excellent movie"
    )

    assert result["review_id"] > 0
    assert result["was_updated"] is False
def test_multiple_reviews_by_same_user(app_env, user, media):
    service = ReviewService(cache=TTLMemoryCache())

    first = service.add_review(
        user, media, 4, "Good movie"
    )

    second = service.add_review(
        user, media, 5, "Excellent movie"
    )

    # A second individual review updates the existing record.
    assert first["review_id"] == second["review_id"]

    assert first["was_updated"] is False
    assert second["was_updated"] is True

    reviews = ReviewRepository().reviews_for_media(media)

    assert len(reviews) == 1
    assert reviews[0]["rating"] == 5
    assert reviews[0]["comment"] == "Excellent movie"
# def test_multiple_reviews_by_same_user(app_env, user, media):
#     service = ReviewService(cache=TTLMemoryCache())

#     first = service.add_review(
#         user, media, 4, "Good movie"
#     )

#     second = service.add_review(
#         user, media, 5, "Excellent movie"
#     )

#     assert first["review_id"] != second["review_id"]
#     assert first["was_updated"] is False
#     assert second["was_updated"] is False

#     reviews = ReviewRepository().reviews_for_media(media)

#     assert len(reviews) == 2
#     assert reviews[0]["rating"] == 5
# def test_update_existing_review(app_env, user, media):
#     service = ReviewService(cache=TTLMemoryCache())

#     first = service.add_review(
#         user, media, 4, "Good movie"
#     )

#     second = service.add_review(
#         user, media, 5, "Excellent movie"
#     )

#     assert first["review_id"] == second["review_id"]
#     assert second["was_updated"] is True


def test_invalid_rating(app_env, user, media):
    service = ReviewService(cache=TTLMemoryCache())

    with pytest.raises(ValueError):
        service.add_review(
            user, media, 6, "Invalid rating"
        )


def test_empty_comment_rejected(app_env, user, media):
    service = ReviewService(cache=TTLMemoryCache())

    with pytest.raises(ValueError):
        service.add_review(user, media, 5, "   ")


def test_invalid_media_rejected(app_env, user):
    service = ReviewService(cache=TTLMemoryCache())

    with pytest.raises(ValueError):
        service.add_review(
            user, 99999, 5, "Unknown media"
        )


def test_review_cache_invalidation(app_env, user, media):
    cache = TTLMemoryCache()
    service = ReviewService(cache=cache)

    service.add_review(user, media, 4, "Good")

    first = service.get_reviews(media)

    assert first[0]["rating"] == 4

    service.add_review(user, media, 5, "Excellent")

    assert cache.get(f"reviews:{media}") is None

    second = service.get_reviews(media)

    assert second[0]["rating"] == 5


def test_top_rated_media(app_env, user, media):
    ReviewService(cache=TTLMemoryCache()).add_review(
        user, media, 5, "Excellent"
    )

    results = ReviewRepository().top_rated()

    assert len(results) == 1
    assert results[0]["average_rating"] == 5


def test_recommendations_exclude_reviewed_media(
    app_env, user, media
):
    ReviewService(cache=TTLMemoryCache()).add_review(
        user, media, 5, "Excellent"
    )

    recommendations = ReviewRepository().recommendations(user)

    assert all(
        item["id"] != media for item in recommendations
    )
