from concurrent.futures import ThreadPoolExecutor

from media_review.repositories.review_repository import ReviewRepository
from media_review.services.review_service import ReviewService
from media_review.cache.memory_cache import TTLMemoryCache


def test_concurrent_bulk_reviews_append_all(app_env, user, media):
    """Concurrent bulk submissions must each create a distinct review."""
    service = ReviewService(cache=TTLMemoryCache())
    submission_count = 10

    def submit(index):
        return service.add_review(
            user,
            media,
            (index % 5) + 1,
            f"Concurrent bulk review {index}",
            append=True,
        )

    with ThreadPoolExecutor(max_workers=5) as pool:
        results = list(pool.map(submit, range(submission_count)))

    reviews = ReviewRepository().reviews_for_media(media)

    assert len(results) == submission_count
    assert len(reviews) == submission_count
    assert len({result["review_id"] for result in results}) == submission_count
    assert len({review["id"] for review in reviews}) == submission_count
    assert {review["comment"] for review in reviews} == {
        f"Concurrent bulk review {index}"
        for index in range(submission_count)
    }


def test_concurrent_single_reviews_update_one_record(app_env, user, media):
    """Concurrent single-review updates retain one row for the user/media pair."""
    service = ReviewService(cache=TTLMemoryCache())
    submission_count = 8

    def submit(index):
        return service.add_review(
            user,
            media,
            (index % 5) + 1,
            f"Single review update {index}",
        )

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(submit, range(submission_count)))

    reviews = ReviewRepository().reviews_for_media(media)

    assert len(results) == submission_count
    assert len(reviews) == 1
    assert len({result["review_id"] for result in results}) == 1
    assert reviews[0]["comment"].startswith("Single review update ")
