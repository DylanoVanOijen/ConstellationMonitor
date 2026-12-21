from collections.abc import Callable, Iterable

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app import cli
from app.auth.passwords import verify_password
from app.auth.sessions import create_session
from app.config import Settings
from app.models.user import User, UserSession


EMAIL = "admin@example.com"
PASSWORD = "correct horse battery staple"
NEW_PASSWORD = "an entirely different passphrase"


def prompt_from(answers: Iterable[str]) -> Callable[[str], str]:
    remaining = iter(answers)

    def prompt(_label: str) -> str:
        return next(remaining)

    return prompt


def failing_prompt(_label: str) -> str:
    raise AssertionError("Password prompt should not be reached")


def run(
    test_database: sessionmaker[Session],
    *args: str,
    prompt: Callable[[str], str] = failing_prompt,
) -> int:
    return cli.main(list(args), session_factory=test_database, prompt=prompt)


def get_users(test_database: sessionmaker[Session]) -> list[User]:
    with test_database() as db:
        return list(db.scalars(select(User).order_by(User.id)))


def test_create_admin_creates_hashed_admin_account(
    test_database: sessionmaker[Session],
    capsys: pytest.CaptureFixture[str],
) -> None:
    exit_code = run(
        test_database,
        "create-admin",
        "--email",
        " Admin@Example.com ",
        prompt=prompt_from([PASSWORD, PASSWORD]),
    )

    assert exit_code == 0
    users = get_users(test_database)
    assert len(users) == 1
    assert users[0].email == EMAIL
    assert users[0].role == "admin"
    assert users[0].is_active is True
    assert users[0].password_hash.startswith("$argon2id$")
    assert verify_password(users[0].password_hash, PASSWORD)

    output = capsys.readouterr()
    assert PASSWORD not in output.out + output.err
    assert EMAIL in output.out


def test_create_admin_allows_additional_admins(
    test_database: sessionmaker[Session],
) -> None:
    run(test_database, "create-admin", "--email", EMAIL,
        prompt=prompt_from([PASSWORD, PASSWORD]))

    exit_code = run(
        test_database,
        "create-admin",
        "--email",
        "second@example.com",
        prompt=prompt_from([PASSWORD, PASSWORD]),
    )

    assert exit_code == 0
    assert [user.email for user in get_users(test_database)] == [
        EMAIL,
        "second@example.com",
    ]


def test_create_admin_refuses_existing_account_before_prompting(
    test_database: sessionmaker[Session],
    capsys: pytest.CaptureFixture[str],
) -> None:
    run(test_database, "create-admin", "--email", EMAIL,
        prompt=prompt_from([PASSWORD, PASSWORD]))

    exit_code = run(test_database, "create-admin", "--email", "ADMIN@example.com")

    assert exit_code == 1
    assert "already exists" in capsys.readouterr().err
    assert len(get_users(test_database)) == 1


@pytest.mark.parametrize(
    "answers",
    [
        [PASSWORD, PASSWORD + "x"],
        ["too short", "too short"],
    ],
)
def test_create_admin_rejects_invalid_password_input(
    test_database: sessionmaker[Session],
    answers: list[str],
) -> None:
    exit_code = run(
        test_database,
        "create-admin",
        "--email",
        EMAIL,
        prompt=prompt_from(answers),
    )

    assert exit_code == 1
    assert get_users(test_database) == []


def test_create_admin_rejects_invalid_email(
    test_database: sessionmaker[Session],
) -> None:
    assert run(test_database, "create-admin", "--email", "not-an-email") == 1
    assert get_users(test_database) == []


def test_cli_does_not_accept_password_arguments(
    test_database: sessionmaker[Session],
) -> None:
    with pytest.raises(SystemExit):
        run(
            test_database,
            "create-admin",
            "--email",
            EMAIL,
            "--password",
            PASSWORD,
        )


def create_admin_with_session(
    test_database: sessionmaker[Session],
) -> None:
    run(test_database, "create-admin", "--email", EMAIL,
        prompt=prompt_from([PASSWORD, PASSWORD]))
    with test_database() as db:
        user = db.scalars(select(User)).one()
        create_session(db, user, Settings.from_env({}))
        db.commit()


def test_reset_password_replaces_hash_and_revokes_sessions(
    test_database: sessionmaker[Session],
) -> None:
    create_admin_with_session(test_database)

    exit_code = run(
        test_database,
        "reset-password",
        "--email",
        EMAIL,
        prompt=prompt_from([NEW_PASSWORD, NEW_PASSWORD]),
    )

    assert exit_code == 0
    user = get_users(test_database)[0]
    assert verify_password(user.password_hash, NEW_PASSWORD)
    assert not verify_password(user.password_hash, PASSWORD)
    with test_database() as db:
        sessions = list(db.scalars(select(UserSession)))
    assert all(session.revoked_at is not None for session in sessions)


def test_reset_password_for_unknown_user_fails(
    test_database: sessionmaker[Session],
) -> None:
    assert run(test_database, "reset-password", "--email", EMAIL) == 1


def test_revoke_sessions_command(
    test_database: sessionmaker[Session],
    capsys: pytest.CaptureFixture[str],
) -> None:
    create_admin_with_session(test_database)

    exit_code = run(test_database, "revoke-sessions", "--email", EMAIL)

    assert exit_code == 0
    assert "1 active session(s) revoked" in capsys.readouterr().out
    with test_database() as db:
        session = db.scalars(select(UserSession)).one()
    assert session.revoked_at is not None
