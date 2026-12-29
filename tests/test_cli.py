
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
