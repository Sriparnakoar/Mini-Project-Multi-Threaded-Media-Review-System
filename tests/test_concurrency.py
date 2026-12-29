
from concurrent.futures import ThreadPoolExecutor

from media_review.repositories.media_repository import MediaRepository
from media_review.repositories.review_repository import ReviewRepository
from media_review.services.review_service import ReviewService
from media_review.cache.memory_cache import TTLMemoryCache


def test_concurrent_reviews(app_env, user):
    media_repo = MediaRepository()

    media_ids = [
        media_repo.add(
            "movie",
            f"Movie {i}",
            "Sci-Fi",
            "Test"
        )
        for i in range(5)
    ]

    service = ReviewService(cache=TTLMemoryCache())

    def submit(media_id):
        return service.add_review(
            user, media_id, 5, "Concurrent review"
        )

    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(submit, media_ids))

    assert len(results) == 5
    assert all(result["review_id"] > 0 for result in results)

    for media_id in media_ids:
        reviews = ReviewRepository().reviews_for_media(media_id)
        assert len(reviews) == 1


def test_concurrent_upsert_keeps_one_review(
    app_env, user, media
):
    service = ReviewService(cache=TTLMemoryCache())

    def submit(index):
        return service.add_review(
            user,
            media,
            index % 6,
            f"Review {index}"
        )

    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(submit, range(3)))

    assert len(results) == 3

    reviews = ReviewRepository().reviews_for_media(media)

    # UNIQUE(user_id, media_id) must prevent duplicate rows.
    assert len(reviews) == 1
