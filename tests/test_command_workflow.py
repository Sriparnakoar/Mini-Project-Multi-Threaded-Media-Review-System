"""End-to-end checks for the user-facing media-review CLI commands."""

import csv

from media_review.cli import main
from media_review.database.connection import get_connection
from media_review.repositories.media_repository import MediaRepository
from media_review.repositories.review_repository import ReviewRepository
from media_review.repositories.notification_repository import NotificationRepository
from media_review.security.tokens import create_access_token
from media_review.services.review_service import ReviewService
from media_review.cache.memory_cache import TTLMemoryCache


def token_for(user_id, username):
    return create_access_token(user_id, username)


def test_list_and_search_show_added_media(app_env, capsys):
    media_id = MediaRepository().add(
        "movie", "Arrival", "Sci-Fi", "First contact"
    )

    assert main(["--list"]) == 0
    listed = capsys.readouterr().out
    assert "Arrival" in listed
    assert "Sci-Fi" in listed

    assert main(["--search", "arriv"]) == 0
    searched = capsys.readouterr().out
    assert "Arrival" in searched
    assert str(media_id) in searched


def test_single_review_command_updates_existing_review(
    app_env, user, media, capsys
):
    token = token_for(user, "tester")

    assert main(["--review", str(media), "3", "Good movie", "--token", token]) == 0
    first_output = capsys.readouterr().out
    assert "Review created" in first_output

    assert main(["--review", str(media), "5", "Excellent movie", "--token", token]) == 0
    second_output = capsys.readouterr().out
    assert "Review updated" in second_output

    rows = ReviewRepository().reviews_for_media(media)
    own_rows = [row for row in rows if row["user_id"] == user]
    assert len(own_rows) == 1
    assert float(own_rows[0]["rating"]) == 5
    assert own_rows[0]["comment"] == "Excellent movie"


def test_bulk_review_appends_rows_even_for_same_media(
    app_env, user, media, tmp_path, capsys
):
    csv_path = tmp_path / "reviews.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["media_id", "rating", "comment"])
        writer.writerow([media, 4, "Bulk review one"])
        writer.writerow([media, 5, "Bulk review two"])

    token = token_for(user, "tester")
    assert main(["--bulk-review", str(csv_path), "--token", token, "--workers", "2"]) == 0
    output = capsys.readouterr().out
    assert "2 created, 0 updated, 0 failed" in output

    rows = ReviewRepository().reviews_for_media(media)
    own_rows = [row for row in rows if row["user_id"] == user]
    assert len(own_rows) == 2
    assert {row["comment"] for row in own_rows} == {
        "Bulk review one", "Bulk review two"
    }


def test_top_rated_output_matches_review_data(
    app_env, user, media, capsys
):
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO reviews(user_id, media_id, rating, comment) VALUES (?, ?, ?, ?)",
            (user, media, 4.5, "Very good"),
        )

    assert main(["--top-rated"]) == 0
    output = capsys.readouterr().out
    assert "Interstellar" in output
    assert "4.5" in output


def test_recommend_command_excludes_users_reviewed_media(
    app_env, user, media, capsys
):
    recommended_id = MediaRepository().add(
        "movie", "The Martian", "Sci-Fi", "A mission on Mars"
    )
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO reviews(user_id, media_id, rating, comment) VALUES (?, ?, ?, ?)",
            (user, media, 5, "Loved it"),
        )

    token = token_for(user, "tester")
    assert main(["--recommend", "--token", token]) == 0
    output = capsys.readouterr().out
    assert "The Martian" in output
    assert "Interstellar" not in output
    assert recommended_id > 0


def test_notification_command_displays_and_marks_notification_read(
    app_env, user, second_user, media, capsys
):
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO favorites(user_id, media_id) VALUES (?, ?)",
            (user, media),
        )

    # Use the service so the Observer creates the notification exactly as in
    # the real review workflow.
    ReviewService(cache=TTLMemoryCache()).add_review(
        second_user, media, 5, "Wonderful movie"
    )

    token = token_for(user, "tester")
    assert main(["--notification", str(media), "--token", token]) == 0
    output = capsys.readouterr().out
    assert "Interstellar" in output
    assert "Wonderful movie" in output
    assert "Marked 1 notification(s) as read" in output
    assert NotificationRepository().list_for_user(user, media) == []
