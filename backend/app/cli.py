"""Administrative command-line interface.

Run from the ``backend`` directory:

    python -m app.cli create-admin --email admin@example.com
    python -m app.cli reset-password --email admin@example.com
    python -m app.cli revoke-sessions --email admin@example.com

Passwords are read interactively with ``getpass`` (or from standard
input when it is not a terminal) and never accepted as command-line
arguments, so they do not end up in shell history or process listings.
"""

import argparse
import getpass
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")

from sqlalchemy.exc import IntegrityError  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.auth.passwords import (  # noqa: E402
    PasswordPolicyError,
    validate_new_password,
)
from app.auth.sessions import revoke_all_user_sessions  # noqa: E402
from app.auth.users import (  # noqa: E402
    InvalidEmailError,
    UserAlreadyExistsError,
    create_user,
    get_user_by_email,
    set_user_password,
    validate_email_address,
)
from app.models.user import UserRole  # noqa: E402


PasswordPrompt = Callable[[str], str]
SessionFactory = Callable[[], Session]


class CliError(Exception):
    pass


def prompt_new_password(prompt: PasswordPrompt) -> str:
    password = prompt("New password: ")
    try:
        validate_new_password(password)
    except PasswordPolicyError as exc:
        raise CliError(str(exc)) from exc

    if prompt("Repeat password: ") != password:
        raise CliError("Passwords do not match")
    return password


def create_admin_command(
    db: Session,
    email: str,
    prompt: PasswordPrompt,
) -> str:
    try:
        normalized = validate_email_address(email)
    except InvalidEmailError as exc:
        raise CliError(str(exc)) from exc

    if get_user_by_email(db, normalized) is not None:
        raise CliError("A user with this email address already exists")

    password = prompt_new_password(prompt)

    try:
        user = create_user(
            db,
            email=normalized,
            password=password,
            role=UserRole.ADMIN,
        )
        db.commit()
    except (UserAlreadyExistsError, IntegrityError) as exc:
        db.rollback()
        raise CliError(
            "A user with this email address already exists"
        ) from exc

    return f"Created admin user {user.email} (id={user.id})"


def reset_password_command(
    db: Session,
    email: str,
    prompt: PasswordPrompt,
) -> str:
    user = get_user_by_email(db, email)
    if user is None:
        raise CliError("No user with this email address exists")

    password = prompt_new_password(prompt)
    set_user_password(db, user, password)
    revoked = revoke_all_user_sessions(db, user.id)
    db.commit()

    return (
        f"Password updated for {user.email}; "
        f"{revoked} active session(s) revoked"
    )


def revoke_sessions_command(db: Session, email: str) -> str:
    user = get_user_by_email(db, email)
    if user is None:
        raise CliError("No user with this email address exists")

    revoked = revoke_all_user_sessions(db, user.id)
    db.commit()
    return f"{revoked} active session(s) revoked for {user.email}"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m app.cli",
        description="Constellation Monitor user administration",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    for name, help_text in (
        ("create-admin", "Create an administrator account"),
        ("reset-password", "Set a new password and revoke all sessions"),
        ("revoke-sessions", "Revoke all active sessions of a user"),
    ):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("--email", required=True)

    return parser


def main(
    argv: Sequence[str] | None = None,
    *,
    session_factory: SessionFactory | None = None,
    prompt: PasswordPrompt = getpass.getpass,
) -> int:
    args = build_parser().parse_args(argv)

    if session_factory is None:
        from app.database import SessionLocal

        session_factory = SessionLocal

    with session_factory() as db:
        try:
            if args.command == "create-admin":
                message = create_admin_command(db, args.email, prompt)
            elif args.command == "reset-password":
                message = reset_password_command(db, args.email, prompt)
            else:
                message = revoke_sessions_command(db, args.email)
        except CliError as exc:
            db.rollback()
            print(f"Error: {exc}", file=sys.stderr)
            return 1

    print(message)
    return 0


if __name__ == "__main__":
    sys.exit(main())
