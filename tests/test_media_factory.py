
import pytest

from media_review.patterns.media_factory import MediaFactory


def test_create_movie():
    item = MediaFactory.create("movie", "Inception")

    assert item.media_type == "movie"
    assert item.title == "Inception"


def test_create_web_show():
    item = MediaFactory.create(
        "web_show", "Dark", "Thriller"
    )

    assert item.media_type == "web_show"
    assert item.genre == "Thriller"


def test_create_song():
    item = MediaFactory.create("song", "Shape of You")

    assert item.media_type == "song"


def test_invalid_media_type():
    with pytest.raises(ValueError):
        MediaFactory.create("documentary", "Unknown")


def test_empty_title():
    with pytest.raises(ValueError):
        MediaFactory.create("movie", "   ")


def test_media_input_normalization():
    item = MediaFactory.create(
        " MOVIE ", "  Interstellar  ", " Sci-Fi "
    )

    assert item.media_type == "movie"
    assert item.title == "Interstellar"
    assert item.genre == "Sci-Fi"
