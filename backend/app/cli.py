"""Administrative command-line interface.

Run from the ``backend`` directory:

    python -m app.cli create-admin --email admin@example.com
    python -m app.cli reset-password --email admin@example.com
    python -m app.cli revoke-sessions --email admin@example.com

Launch Library 2 ingestion (design: docs/ll2-ingestion-design.md):

    python -m app.cli ll2-register-source --source launch_library_2
    python -m app.cli ll2-import initial|incremental|reconcile --source launch_library_2
    python -m app.cli ll2-import retry --source launch_library_2 --run-id 12
    python -m app.cli ll2-import status --source launch_library_2
    python -m app.cli ingestion fail-stale   # threshold: INGESTION_STALE_AFTER_MINUTES

``ingestion fail-stale`` recovers stale running runs (one run per
transaction) and their open request rows, then runs the request backstop
(D32). Exit codes: 0 completed, 4 incomplete (account-scope lock
timeout; run it again later), 1 stopped or an integrity finding (the
report then goes to standard error).

Passwords are read interactively with ``getpass`` (or from standard
input when it is not a terminal) and never accepted as command-line
arguments, so they do not end up in shell history or process listings.
"""

import argparse
import getpass
import os
import sys
from collections.abc import Callable, Mapping, Sequence
from typing import Any
from datetime import date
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
        description="Constellation Monitor administration",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    for name, help_text in (
        ("create-admin", "Create an administrator account"),
        ("reset-password", "Set a new password and revoke all sessions"),
        ("revoke-sessions", "Revoke all active sessions of a user"),
    ):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("--email", required=True)

    register = commands.add_parser(
        "ll2-register-source",
        help="Register a Launch Library 2 data source (import administration)",
    )
    register.add_argument("--source", required=True, choices=LL2_SOURCES)
    register.add_argument("--net-from", type=date.fromisoformat)
    register.add_argument("--net-to", type=date.fromisoformat)
    register.add_argument("--include-suborbital", action="store_true")

    ll2_import = commands.add_parser(
        "ll2-import", help="Run or inspect Launch Library 2 imports"
    )
    ll2_import.add_argument(
        "action",
        choices=("initial", "incremental", "reconcile", "retry", "status"),
    )
    ll2_import.add_argument("--source", required=True, choices=LL2_SOURCES)
    ll2_import.add_argument("--run-id", type=int)

    ingestion = commands.add_parser(
        "ingestion", help="Generic ingestion maintenance"
    )
    # No threshold option: the stale threshold is the central setting
    # INGESTION_STALE_AFTER_MINUTES (decision 67).
    ingestion.add_argument("action", choices=("fail-stale",))

    return parser


def _ll2_source_keys() -> tuple[str, ...]:
    from app.ingestion.sources.launch_library_2.config import SOURCE_KEYS

    return SOURCE_KEYS


LL2_SOURCES = _ll2_source_keys()
INGESTION_COMMANDS = ("ll2-register-source", "ll2-import", "ingestion")


def run_ingestion_command(
    args: argparse.Namespace,
    session_factory: SessionFactory,
    environ: Mapping[str, str],
    *,
    ingestion_engine_factory: Callable[..., Any] | None = None,
) -> tuple[int, str]:
    from app.config import ConfigurationError
    from app.ingestion.sources.launch_library_2 import commands

    if args.command == "ll2-import" and args.action != "status":
        # Configuration errors first (unchanged), then the fail-closed
        # WP6b start-up refusal (D33, decision 139; 6.12.10).
        try:
            commands._settings(args.source, environ)
        except ConfigurationError as exc:
            return commands.EXIT_ERROR, f"Configuration error: {exc}"
        refusal = commands.run_start_refusal()
        if refusal is not None:
            return commands.EXIT_ERROR, refusal
        # The four run actions use the separate, lazily created ingestion
        # engine (WP6b.1; implementation design 6.11.9.6); every other
        # command keeps ``session_factory`` (the general engine).
        return _run_on_ingestion_engine(args, environ, ingestion_engine_factory)
    with session_factory() as db:
        if args.command == "ll2-register-source":
            return commands.register_source_command(
                db, args.source, net_from=args.net_from, net_to=args.net_to,
                include_suborbital=args.include_suborbital,
            )
        if args.command == "ll2-import":
            return commands.status_command(db, args.source, environ=environ)
        return commands.fail_stale_command(db)


def _run_on_ingestion_engine(
    args: argparse.Namespace,
    environ: Mapping[str, str],
    ingestion_engine_factory: Callable[..., Any] | None,
) -> tuple[int, str]:
    """One ingestion engine per CLI run: created here (never at import
    and never for another command), checked fail-closed for its marker,
    disposed in ``finally`` whatever the outcome. An unexpected exception
    keeps its present propagation."""
    from app.config import ConfigurationError, Settings
    from app.ingestion import engine as ingestion_engine
    from app.ingestion.sources.launch_library_2 import commands

    factory = (ingestion_engine.default_ingestion_engine_factory
               if ingestion_engine_factory is None else ingestion_engine_factory)
    try:
        settings = Settings.from_env(environ)
        engine = factory(settings)
    except ConfigurationError as exc:
        return commands.EXIT_ERROR, f"Configuration error: {exc}"
    try:
        try:
            importer_sessions = ingestion_engine.ingestion_session_factory(engine)
        except ConfigurationError as exc:
            return commands.EXIT_ERROR, f"Configuration error: {exc}"
        return commands.import_command(
            importer_sessions, args.source, args.action,
            run_id=args.run_id, environ=environ,
        )
    finally:
        engine.dispose()


def main(
    argv: Sequence[str] | None = None,
    *,
    session_factory: SessionFactory | None = None,
    prompt: PasswordPrompt = getpass.getpass,
    environ: Mapping[str, str] | None = None,
    ingestion_engine_factory: Callable[..., Any] | None = None,
) -> int:
    args = build_parser().parse_args(argv)

    if session_factory is None:
        from app.database import SessionLocal

        session_factory = SessionLocal

    if args.command in INGESTION_COMMANDS:
        code, message = run_ingestion_command(
            args, session_factory, os.environ if environ is None else environ,
            ingestion_engine_factory=ingestion_engine_factory,
        )
        print(message, file=sys.stderr if code == 1 else sys.stdout)
        return code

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
