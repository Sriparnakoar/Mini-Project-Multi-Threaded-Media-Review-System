
from media_review.cli import main


def test_cli_database_initialization(app_env, capsys):
    result = main(["--init-db"])

    output = capsys.readouterr().out

    assert result == 0
    assert "Database initialized" in output


def test_cli_list_media(app_env, capsys):
    result = main(["--list"])

    output = capsys.readouterr().out

    assert result == 0
    assert "No records found" in output


def test_cli_review_requires_login(app_env, caplog):
    result = main([
        "--review",
        "1",
        "5",
        "Test review"
    ])

    assert result == 1
    assert "requires login" in caplog.text


def test_bulk_review_can_create_media_from_csv(app_env, user, tmp_path, capsys):
    from media_review.cli import submit_bulk
    from media_review.repositories.media_repository import MediaRepository
    from media_review.repositories.review_repository import ReviewRepository

    csv_file = tmp_path / "bulk.csv"
    csv_file.write_text(
        "title,media_type,genre,description,rating,comment\n"
        "Arrival,movie,Sci-Fi,First contact,4.5,Thoughtful film\n"
        "Dark,web_show,Thriller,Time mystery,5,Excellent series\n",
        encoding="utf-8"
    )

    submit_bulk(str(csv_file), user, 2)

    output = capsys.readouterr().out
    assert "2 created, 0 updated, 0 failed" in output
    media_rows = MediaRepository().list_all()
    assert {row["title"] for row in media_rows} == {"Arrival", "Dark"}
    assert len(ReviewRepository().reviews_for_media(
        next(row["id"] for row in media_rows if row["title"] == "Arrival")
    )) == 1


def test_bulk_review_existing_media_csv(app_env, user, media, tmp_path, capsys):
    from media_review.cli import submit_bulk
    from media_review.repositories.review_repository import ReviewRepository

    csv_file = tmp_path / "existing.csv"
    csv_file.write_text(
        "media_id,rating,comment\n"
        f"{media},4,Good film\n",
        encoding="utf-8"
    )

    submit_bulk(str(csv_file), user, 1)
    output = capsys.readouterr().out
    assert "1 created, 0 updated, 0 failed" in output
    assert len(ReviewRepository().reviews_for_media(media)) == 1


def test_login_rejects_second_user_in_same_terminal(
    app_env, user, tmp_path, monkeypatch, caplog
):
    from media_review import session
    from media_review.security.tokens import create_access_token
    from media_review.cli import main

    monkeypatch.setattr(session, "SESSION_DIR", tmp_path / ".sessions")
    session.save_session(create_access_token(user, "alice"))

    # If the login prompt is reached, the test should fail: an existing user
    # must not be overwritten by another login in the same terminal.
    monkeypatch.setattr("builtins.input", lambda *_: (_ for _ in ()).throw(AssertionError("login prompt should not run")))
    result = main(["--login"])

    assert result == 1
    assert "Already logged in as 'tester'" in caplog.text
