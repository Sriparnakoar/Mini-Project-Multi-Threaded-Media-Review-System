
# import re
# from pathlib import Path
# from dotenv import set_key

# from media_review.repositories.user_repository import UserRepository
# from media_review.security.passwords import hash_password, verify_password
# from media_review.security.tokens import create_access_token


# class AuthService:

#     def __init__(self, users=None):
#         self.users = users or UserRepository()

#     def register(self, username, email, password):
#         username = username.strip()
#         email = email.strip().lower()

#         if not re.fullmatch(r"[A-Za-z0-9_.-]{3,30}", username):
#             raise ValueError("Invalid username.")

#         if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
#             raise ValueError("Invalid email.")

#         try:
#             user_id = self.users.create(
#                 username,
#                 email,
#                 hash_password(password)
#             )
#         except Exception as exc:
#             if "unique" in str(exc).lower():
#                 raise ValueError(
#                     "Username or email already exists."
#                 ) from exc
#             raise

#         return {
#             "user_id": user_id,
#             "username": username
#         }

#     def login(self, login, password):
#         user = self.users.by_login(login.strip())

#         if not user or not verify_password(
#             password,
#             user["password_hash"]
#         ):
#             raise ValueError("Invalid username or password.")

#         token = create_access_token(
#             user["id"],
#             user["username"]
#         )

#         # Automatically save JWT after successful login
#         save_token_to_env(token)

#         return token


# def save_token_to_env(token):
#     env_path = Path(".env")

#     if not env_path.exists():
#         env_path.touch()

#     set_key(
#         str(env_path),
#         "MEDIA_REVIEW_TOKEN",
#         token
#     )

#     print("JWT token automatically saved to .env")



import re

from media_review.repositories.user_repository import UserRepository
from media_review.security.passwords import hash_password, verify_password
from media_review.security.tokens import create_access_token


class AuthService:

    def __init__(self, users=None):
        self.users = users or UserRepository()

    def register(self, username, email, password):
        username = username.strip()
        email = email.strip().lower()

        if not re.fullmatch(r"[A-Za-z0-9_.-]{3,30}", username):
            raise ValueError("Invalid username.")

        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            raise ValueError("Invalid email.")

        try:
            user_id = self.users.create(
                username,
                email,
                hash_password(password)
            )
        except Exception as exc:
            if "unique" in str(exc).lower():
                raise ValueError(
                    "Username or email already exists."
                ) from exc
            raise

        return {
            "user_id": user_id,
            "username": username
        }

    def login(self, login, password):
        user = self.users.by_login(login.strip())

        if not user or not verify_password(
            password,
            user["password_hash"]
        ):
            raise ValueError("Invalid username or password.")

        # Generate JWT after successful authentication
        token = create_access_token(
            user["id"],
            user["username"]
        )

        # Return token to CLI; do not save it in .env
        return token
