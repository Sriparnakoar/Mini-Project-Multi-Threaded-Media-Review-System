from dataclasses import dataclass

@dataclass(frozen=True)
class MediaItem:
    title: str
    media_type: str
    genre: str = ""
    description: str = ""

class MediaFactory:
    """Factory validates and creates supported media records."""
    TYPES = {"movie", "web_show", "song"}

    @classmethod
    def create(cls, media_type, title, genre="", description=""):
        normalized = media_type.strip().lower()
        if normalized not in cls.TYPES:
            raise ValueError(f"media_type must be one of: {', '.join(sorted(cls.TYPES))}")
        if not title or not title.strip():
            raise ValueError("title cannot be empty")
        return MediaItem(title.strip(), normalized, genre.strip(), description.strip())
