
import argparse
import csv
import getpass
import logging
from concurrent.futures import ThreadPoolExecutor
from textwrap import shorten

from media_review.config import settings
from media_review.database.init_db import initialize_database
from media_review.database.connection import get_connection

from media_review.repositories.user_repository import UserRepository
from media_review.repositories.media_repository import MediaRepository
from media_review.repositories.review_repository import ReviewRepository
from media_review.repositories.notification_repository import NotificationRepository

from media_review.services.auth_service import AuthService
from media_review.services.review_service import ReviewService

from media_review.security.tokens import decode_access_token

from media_review.session import (
    save_session,
    load_session,
    clear_session,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

logger = logging.getLogger("media_review")

MAX_WORKERS = 32
MAX_COLUMN_WIDTH = 42


def authenticate(token):
    if not token:
        raise ValueError(
            "This command requires login. Run --login first or pass --token."
        )

    payload = decode_access_token(token)
    user = UserRepository().by_id(payload["sub"])

    if not user:
        raise ValueError("Token user no longer exists. Please login again.")

    return user


def load_token(args):
    if args.token:
        return args.token
    session = load_session(args.profile)
    return session.get("token") if session else None


def build_parser():
    parser = argparse.ArgumentParser(
        description="CLI Media Review System"
    )

    group = parser.add_mutually_exclusive_group(required=True)

    group.add_argument("--init-db", action="store_true")
    group.add_argument("--register", action="store_true")
    group.add_argument("--login", action="store_true")
    group.add_argument("--logout", action="store_true")
    group.add_argument(
        "--whoami",
        action="store_true",
        help="Display the currently logged-in user",
    )

    group.add_argument(
        "--notification-history",
        action="store_true",
        help="Display all read and unread notifications",
    )

    group.add_argument("--list", action="store_true")
    group.add_argument("--search", metavar="TITLE")

    group.add_argument(
        "--review",
        nargs=3,
        metavar=("MEDIA_ID", "RATING", "COMMENT"),
    )

    group.add_argument("--bulk-review", metavar="CSV_FILE")
    group.add_argument("--top-rated", action="store_true")
#     group.add_argument(
#     "--recommend",
#     nargs="?",
#     type=int,
#     const=None,
#     metavar="USER_ID",
#     help="Get recommendations for a specific user ID"
# )
    group.add_argument("--recommend", action="store_true")
    group.add_argument("--notification", type=int, metavar="MEDIA_ID")
    group.add_argument("--favorite", type=int, metavar="MEDIA_ID")

    group.add_argument(
        "--add-media",
        nargs=4,
        metavar=("TYPE", "TITLE", "GENRE", "DESCRIPTION"),
    )

    group.add_argument("--show-reviews", type=int, metavar="MEDIA_ID")

    parser.add_argument("--token", help="Optional JWT access token")

    parser.add_argument(
        "--workers",
        type=int,
        default=5,
        help="Bulk worker threads (1-32; default: 5)",
    )

    parser.add_argument(
        "--profile",
        default="default",
        help="Select the user session profile",
    )

    parser.add_argument("--limit", type=int, default=10)

    return parser


def prompt_register():
    username = input("Username: ").strip()
    email = input("Email: ").strip()
    password = getpass.getpass("Password (min 10 chars): ")

    print(AuthService().register(username, email, password))


def prompt_login(profile):
    existing = load_session(profile)
    if existing:
        existing_user = authenticate(existing["token"])
        raise ValueError(
            f"Already logged in as '{existing_user['username']}' in this terminal. "
            "Run --logout before switching users, or use another terminal."
        )

    username = input("Username or email: ").strip()
    password = getpass.getpass("Password: ")

    token = AuthService().login(username, password)

    if not token:
        print("Login failed.")
        return

    save_session(token, profile)

    print("Login successful!")



def format_value(value, width=MAX_COLUMN_WIDTH):
    if value is None:
        value = ""

    value = " ".join(str(value).split())

    return shorten(
        value,
        width=width,
        placeholder="...",
    )


def print_rows(rows):
    if not rows:
        print("No records found.")
        return

    rows = [dict(row) for row in rows]

    columns = list(rows[0].keys())

    widths = {}

    for column in columns:
        values = [
            format_value(row.get(column, ""))
            for row in rows
        ]

        widths[column] = min(
            MAX_COLUMN_WIDTH,
            max(len(str(column)), *(len(value) for value in values)),
        )

    header = " | ".join(
        str(column).ljust(widths[column])
        for column in columns
    )

    separator = "-+-".join(
        "-" * widths[column]
        for column in columns
    )

    print(header)
    print(separator)

    for row in rows:
        print(
            " | ".join(
                format_value(
                    row.get(column, "")
                ).ljust(widths[column])
                for column in columns
            )
        )


def display_notification_history(notifications):
    if not notifications:
        print("\nNo notification history found.")
        return

    print("\n========== NOTIFICATION HISTORY ==========\n")

    read_count = 0
    unread_count = 0

    for notification in notifications:

        is_read = bool(notification.get("is_read"))

        status = "READ" if is_read else "UNREAD"

        if is_read:
            read_count += 1
        else:
            unread_count += 1

        print(f"Notification ID : {notification.get('id', '-')}")
        print(
            f"Media           : "
            f"{notification.get('title', 'Unknown media')}"
        )
        print(f"Status          : {status}")
        print(
            f"Created at      : "
            f"{notification.get('created_at', '-')}"
        )

        print("Message:")
        print(notification.get("message") or "(No message)")

        print("-" * 55)

    print("\nNotification summary")
    print(f"Total  : {len(notifications)}")
    print(f"Read   : {read_count}")
    print(f"Unread : {unread_count}")

def submit_bulk(path, user_id, workers, output_format="table"):

    if not 1 <= workers <= MAX_WORKERS:
        raise ValueError(
            f"--workers must be between 1 and {MAX_WORKERS}."
        )

    with open(path, newline="", encoding="utf-8-sig") as file:

        reader = csv.DictReader(file)

        if not reader.fieldnames:
            raise ValueError("CSV file is empty.")

        reader.fieldnames = [
            name.strip().lower()
            for name in reader.fieldnames
        ]

        headers = set(reader.fieldnames)

        if {"media_id", "rating", "comment"}.issubset(headers):
            mode = "by_id"

        elif {
            "title", "media_type", "rating", "comment"
        }.issubset(headers):
            mode = "by_title"

        else:
            raise ValueError(
                "Invalid CSV headers."
            )

        rows = list(reader)

    if not rows:
        print("CSV contains no review records.")
        return

    results = []
    valid_rows = []

    # Validate rows independently.
    for row_number, raw_row in enumerate(rows, start=2):

        row = {
            str(key).strip().lower(): (value or "").strip()
            for key, value in raw_row.items()
            if key
        }

        try:

            rating = float(row.get("rating", ""))

            if not 0 <= rating <= 5:
                raise ValueError(
                    "Rating must be between 0 and 5."
                )

            if not row.get("comment"):
                raise ValueError(
                    "Comment cannot be empty."
                )

            if mode == "by_id":

                media_id = int(row.get("media_id", ""))

                if media_id <= 0:
                    raise ValueError(
                        "Media ID must be positive."
                    )

                if row.get("title") and not row.get("media_type"):
                    raise ValueError(
                        "Media type required with title."
                    )

                if row.get("media_type") and not row.get("title"):
                    raise ValueError(
                        "Title required with media type."
                    )

            else:

                if not row.get("title") or not row.get("media_type"):
                    raise ValueError(
                        "Title and media type are required."
                    )

            # Do not reject duplicate media IDs.
            valid_rows.append(
                (row_number, row, rating)
            )

        except (ValueError, TypeError) as exc:

            results.append(
                (
                    row_number,
                    "failed",
                    f"Row {row_number}: {exc}"
                )
            )

    service = ReviewService()
    media_repo = MediaRepository()

    def process_one(row_number, row, rating):

        try:

            if mode == "by_id":

                media_id = int(row["media_id"])

                if not media_repo.exists(media_id):

                    if row.get("title") and row.get("media_type"):

                        media_repo.add_with_id(
                            media_id,
                            row["media_type"],
                            row["title"],
                            row.get("genre", ""),
                            row.get("description", "")
                        )

                    else:

                        # Automatically create missing media.
                        media_repo.add_with_id(
                            media_id,
                            "movie",
                            f"Media {media_id}",
                            "Unknown",
                            "Automatically created during bulk import."
                        )

            else:

                media_id = media_repo.get_or_create(
                    row["media_type"],
                    row["title"],
                    row.get("genre", ""),
                    row.get("description", "")
                )

            result = service.add_review(
                user_id,
                media_id,
                rating,
                row["comment"],
                append=True
            )

            return (
                row_number,
                "created",
                f"Row {row_number}: Review "
                f"#{result['review_id']} created "
                f"for media #{media_id}"
            )

        except Exception as exc:

            return (
                row_number,
                "failed",
                f"Row {row_number}: {exc}"
            )

    # Concurrent processing.
    with ThreadPoolExecutor(max_workers=workers) as pool:

        futures = [
            pool.submit(
                process_one,
                row_number,
                row,
                rating
            )
            for row_number, row, rating in valid_rows
        ]

        for future in futures:
            results.append(future.result())

    results.sort(key=lambda item: item[0])

    created = sum(
        status == "created"
        for _, status, _ in results
    )

    failed = sum(
        status == "failed"
        for _, status, _ in results
    )

    print("\nBulk Review Results")
    print("=" * 55)

    for _, _, message in results:
        print(message)

    print("=" * 55)
    print("Bulk Import Summary")
    print(f"Created : {created}")
    print("Updated : 0")
    print(f"Failed  : {failed}")
    print(f"Total   : {len(results)}")

    print(
        f"{created} created, 0 updated, {failed} failed"
    )
    # print("Bulk Import Summary")
    # print(f"Created : {created}")
    # print("Updated : 0 (append-only reviews)")
    # print(f"Failed  : {failed}")
    # print(f"Total   : {len(results)}")

def main(argv=None):

    args = build_parser().parse_args(argv)

    try:

        settings.validate()
        initialize_database()

        if args.init_db:

            print(
                f"Database initialized: {settings.database_path}"
            )

        elif args.register:

            prompt_register()

        elif args.login:

            prompt_login(args.profile)

        elif args.logout:

            clear_session(args.profile)
            # print(f"Logged out of profile: {args.profile}")

        elif args.whoami:

            user = authenticate(load_token(args))
            print(f"Logged in as: {user['username']}")
            print(f"User ID: {user['id']}")
            # print(f"Session profile: {args.profile}")

        elif args.list:

            print_rows(MediaRepository().list_all())

        elif args.search is not None:

            print_rows(
                MediaRepository().search(args.search)
            )

        elif args.review:

            user = authenticate(load_token(args))

            media_id, rating, comment = args.review

            result = ReviewService().add_review(
                user["id"],
                int(media_id),
                rating,
                comment,
            )

            action = "updated" if result["was_updated"] else "created"
            print(f"Review {action}. Review ID: {result['review_id']}")

        elif args.bulk_review:

            user = authenticate(load_token(args))

            submit_bulk(
                args.bulk_review,
                user["id"],
                args.workers,
            )

        elif args.top_rated:

            print_rows(
                ReviewRepository().top_rated(args.limit)
            )

        elif args.recommend:

            user = authenticate(load_token(args))

            recommendations = ReviewRepository().recommendations(
                user["id"],
                args.limit,
            )

            if recommendations:

                print("\nRecommended media for you:\n")
                print_rows(recommendations)

            else:

                print(
                    "\nNo recommendations available right now.\n"
                    "You may have reviewed all eligible media, or "
                    "there may be no matching content.\n"
                    "Try adding more media to discover new recommendations."
                )

        elif args.notification is not None:

            user = authenticate(load_token(args))

            repository = NotificationRepository()

            rows = repository.list_for_user(
                user["id"],
                args.notification,
            )

            if not rows:

                print(
                    "No unread notifications found for this media."
                )

            else:

                display_notification_history(rows)

                marked_count = repository.mark_read(
                    user["id"],
                    [row["id"] for row in rows],
                )

                print(
                    f"\nMarked {marked_count} notification(s) as read."
                )

        elif args.notification_history:

            user = authenticate(load_token(args))

            notifications = (
                NotificationRepository().list_history_for_user(
                    user["id"]
                )
            )

            display_notification_history(notifications)

        elif args.favorite is not None:

            user = authenticate(load_token(args))

            if not MediaRepository().exists(args.favorite):

                raise ValueError(
                    f"Media ID {args.favorite} does not exist."
                )

            with get_connection() as conn:

                cursor = conn.execute(
                    """
                    INSERT OR IGNORE INTO favorites(user_id, media_id)
                    VALUES (?, ?)
                    """,
                    (user["id"], args.favorite),
                )

                added = cursor.rowcount == 1

            if added:

                print(
                    "Media added to favorites. "
                    "You will receive CLI notifications for new reviews."
                )

            else:

                print(
                    "This media is already in your favorites."
                )

        elif args.add_media:

            media_type, title, genre, description = args.add_media

            media_id = MediaRepository().add(
                media_type,
                title,
                genre,
                description,
            )

            print(f"Media added with ID {media_id}")

        elif args.show_reviews is not None:

            print_rows(
                ReviewService().get_reviews(args.show_reviews)
            )

        return 0

    except Exception as exc:

        logger.error("%s", exc)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
