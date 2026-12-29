
import argparse
import csv
import getpass
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed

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
    clear_session
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s"
)

logger = logging.getLogger("media_review")


def authenticate(token):
    if not token:
        raise ValueError(
            "This command requires login. Run --login first or pass --token."
        )

    payload = decode_access_token(token)

    user = UserRepository().by_id(payload["sub"])

    if not user:
        raise ValueError(
            "Token user no longer exists. Please register/login again."
        )

    return user


def load_token(args):
    """
    Priority:
    1. Explicit token passed through CLI.
    2. Token stored in the selected profile's session file.
    """
    return args.token or load_session(args.profile)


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
        "--notification-history",
        action="store_true",
        help="Display all read and unread notifications"
    )
    group.add_argument("--list", action="store_true")
    group.add_argument("--search", metavar="TITLE")

    group.add_argument(
        "--review",
        nargs=3,
        metavar=("MEDIA_ID", "RATING", "COMMENT")
    )

    group.add_argument("--bulk-review", metavar="CSV_FILE")
    group.add_argument("--top-rated", action="store_true")
    group.add_argument("--recommend",action="store_true")
    # group.add_argument("--recommend", type=int, metavar="USER_ID")
    group.add_argument("--notification", type=int, metavar="MEDIA_ID")
    group.add_argument("--favorite", type=int, metavar="MEDIA_ID")

    group.add_argument(
        "--add-media",
        nargs=4,
        metavar=("TYPE", "TITLE", "GENRE", "DESCRIPTION")
    )

    group.add_argument("--show-reviews", type=int, metavar="MEDIA_ID")

    parser.add_argument(
        "--token",
        help="Optional JWT access token"
    )

    parser.add_argument(
        "--workers",
        type=int,
        default=5,
        help="Bulk worker threads (default: 5)"
    )
    parser.add_argument(
        "--profile",
        default="default",
        help="Select the user session profile (default: default)"
    )
    parser.add_argument("--limit", type=int, default=10)

    return parser

def prompt_register():
    username = input("Username: ").strip()
    email = input("Email: ").strip()
    password = getpass.getpass("Password (min 10 chars): ")
    print(AuthService().register(username, email, password))

def prompt_login(profile):
    username = input("Username or email: ").strip()
    password = getpass.getpass("Password: ")

    token = AuthService().login(username, password)

    save_session(token, profile)

    print("Login successful!")

# def prompt_login():
#     username = input("Username or email: ").strip()

#     password = getpass.getpass("Password: ")

#     token = AuthService().login(username, password)

#     if not token:
#         print("Login failed.")
#         return

#     save_session(token)

#     print("Login successful!")
#     print("Your session has been saved in session.json.")
#     print("You can now use protected commands.")

def print_rows(rows):
    if not rows:
        print("No records found.")
        return
    for row in rows:
        print(" | ".join(f"{k}={v}" for k, v in row.items()))

def submit_bulk(path, user_id, workers):
    if workers < 1 or workers > 32:
        raise ValueError("--workers must be between 1 and 32.")

    service = ReviewService()

    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)

        if not reader.fieldnames:
            raise ValueError("CSV file is empty or missing headers.")

        reader.fieldnames = [
            name.strip().lower() if name else ""
            for name in reader.fieldnames
        ]

        required = {"media_id", "rating", "comment"}

        if not required.issubset(set(reader.fieldnames)):
            raise ValueError(
                "CSV must have headers: media_id,rating,comment"
            )

        rows = list(reader)

    valid_rows = []
    results = []
    seen_media_ids = set()

    for index, row in enumerate(rows, start=2):
        try:
            media_id = int(row["media_id"])

            if media_id in seen_media_ids:
                results.append((
                    index,
                    "failed",
                    f"Row {index}: duplicate media ID {media_id} "
                    "in this CSV."
                ))
                continue

            seen_media_ids.add(media_id)

            valid_rows.append((index, row, media_id))

        except (TypeError, ValueError):
            results.append((
                index,
                "failed",
                f"Row {index}: media_id must be a valid integer."
            ))

    # Step 3: Process unique valid rows concurrently.
    def one(index, row, media_id):
        try:
            result = service.add_review(
                user_id,
                media_id,
                row["rating"],
                row["comment"]
            )

            if result["was_updated"]:
                status = "updated"
                message = (
                    f"Row {index}: updated review "
                    f"#{result['review_id']} for media {media_id}"
                )
            else:
                status = "created"
                message = (
                    f"Row {index}: created review "
                    f"#{result['review_id']} for media {media_id}"
                )

            return index, status, message

        except Exception as exc:
            return index, "failed", f"Row {index}: {exc}"

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [
            pool.submit(one, index, row, media_id)
            for index, row, media_id in valid_rows
        ]

        for future in as_completed(futures):
            results.append(future.result())

    # Step 4: Display results in original CSV row order.
    results.sort(key=lambda item: item[0])

    for _, _, message in results:
        print(message)

    created = sum(status == "created" for _, status, _ in results)
    updated = sum(status == "updated" for _, status, _ in results)
    failed = sum(status == "failed" for _, status, _ in results)

    print(
        f"Bulk complete: {created} created, "
        f"{updated} updated, {failed} failed."
    )

# def submit_bulk(path, user_id, workers):
#     if workers < 1 or workers > 32:
#         raise ValueError("--workers must be between 1 and 32.")
#     service = ReviewService()
#     with open(path, newline="", encoding="utf-8-sig") as f:
#         reader = csv.DictReader(f)
#         required = {"media_id", "rating", "comment"}
#         if not reader.fieldnames or not required.issubset({x.strip() for x in reader.fieldnames}):
#             raise ValueError("CSV must have headers: media_id,rating,comment")
#         rows = list(reader)
#     def one(index, row):
#         try:
#             media_id = int(row["media_id"])
#             result = service.add_review(user_id, media_id, row["rating"], row["comment"])
#             return index, True, f"Row {index}: saved review #{result['review_id']} for media {media_id}"
#         except Exception as exc:
#             return index, False, f"Row {index}: {exc}"
#     results = []
#     with ThreadPoolExecutor(max_workers=workers) as pool:
#         futures = [pool.submit(one, i, row) for i, row in enumerate(rows, 2)]
#         for future in as_completed(futures):
#             results.append(future.result())
#     for _, _, message in sorted(results):
#         print(message)
#     print(f"Bulk complete: {sum(ok for _,ok,_ in results)} succeeded, {sum(not ok for _,ok,_ in results)} failed.")

def main(argv=None):
    args = build_parser().parse_args(argv)

    try:
        settings.validate()
        initialize_database()

        if args.init_db:
            print(f"Database initialized: {settings.database_path}")

        elif args.register:
            prompt_register()
        elif args.login:
            prompt_login(args.profile)

        elif args.logout:
            clear_session(args.profile)
        # elif args.login:
        #     prompt_login()

        # elif args.logout:
        #     clear_session()

        elif args.list:
            print_rows(MediaRepository().list_all())

        elif args.search is not None:
            print_rows(MediaRepository().search(args.search))

        elif args.review:
            user = authenticate(load_token(args))

            media_id, rating, comment = args.review

            result = ReviewService().add_review(
                user["id"], int(media_id), rating, comment
            )

            print(f"Review saved. Review ID: {result['review_id']}")

        elif args.bulk_review:
            user = authenticate(load_token(args))

            submit_bulk(
                args.bulk_review,
                user["id"],
                args.workers
            )

        elif args.top_rated:
            print_rows(ReviewRepository().top_rated(args.limit))
        # elif args.recommend:
        #     user = authenticate(load_token(args))

        #     print_rows(
        #         ReviewRepository().recommendations(
        #             user["id"], args.limit
        #         )
        #     )
        elif args.recommend:
            user = authenticate(load_token(args))

            recommendations = ReviewRepository().recommendations(
                user["id"],
                args.limit
            )

            if recommendations:
                print("\nRecommended media for you:\n")
                print_rows(recommendations)
            else:
                print(
                    "\nNo recommendations available right now."
                    "\nYou have reviewed all eligible media, or "
                    "there is no matching content."
                    "\nTry adding more media to discover new recommendations."
                )
        elif args.notification is not None:
            user = authenticate(load_token(args))

            repository = NotificationRepository()

            rows = repository.list_for_user(
                user["id"], args.notification
            )

            print_rows(rows)

            repository.mark_read(
                user["id"],
                [r["id"] for r in rows]
            )
        elif args.notification_history:
            user = authenticate(load_token(args))

            notifications = NotificationRepository().list_history_for_user(
                user["id"]
            )

            if notifications:
                print("\nNotification History:\n")

                for notification in notifications:
                    status = (
                        "READ" if notification["is_read"] else "UNREAD"
                    )

                    print(f"Notification ID: {notification['id']}")
                    print(f"Media: {notification['title']}")
                    print(f"Status: {status}")
                    print(f"Message:\n{notification['message']}")
                    print("-" * 50)
            else:
                print("No notification history found.")
        elif args.favorite is not None:
            user = authenticate(load_token(args))

            if not MediaRepository().exists(args.favorite):
                raise ValueError("Media ID does not exist.")

            with get_connection() as conn:
                cursor = conn.execute(
                    """
                    INSERT OR IGNORE INTO favorites(user_id, media_id)
                    VALUES(?, ?)
                    """,
                    (user["id"], args.favorite)
                )

                added = cursor.rowcount == 1

            if added:
                print(
                    "Media added to favorites. "
                    "You will receive CLI notifications for new reviews."
                )
            else:
                print("This media is already in your favorites.")

        elif args.add_media:
            media_type, title, genre, description = args.add_media

            media_id = MediaRepository().add(
                media_type, title, genre, description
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
