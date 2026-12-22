from getpass import getpass

from sqlalchemy import func, select, update

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import User, UserRole

target_email = "admin@inventory.local"
session = SessionLocal()

try:
    account = session.execute(
        select(User.email, User.role, User.is_active).where(
            func.lower(User.email) == target_email
        )
    ).one_or_none()

    if account is None:
        raise SystemExit("Target account not found. No changes made.")
    if account.role != UserRole.ADMIN:
        raise SystemExit("Target account is not ADMIN. No changes made.")
    if not account.is_active:
        raise SystemExit("Target account is inactive. No changes made.")

    password = getpass("New password (12–128 characters): ")
    confirmation = getpass("Confirm new password: ")

    if not 12 <= len(password) <= 128:
        raise SystemExit("Password length is invalid. No changes made.")
    if password != confirmation:
        raise SystemExit("Passwords did not match. No changes made.")

    result = session.execute(
        update(User)
        .where(
            func.lower(User.email) == target_email,
            User.role == UserRole.ADMIN,
            User.is_active.is_(True),
        )
        .values(password_hash=hash_password(password))
    )

    if result.rowcount != 1:
        session.rollback()
        raise SystemExit("Account changed or no longer matches. No password update made.")

    session.commit()
    print("Password reset completed for admin@inventory.local.")
except SystemExit:
    session.rollback()
    raise
except Exception:
    session.rollback()
    print("Reset did not complete cleanly. Check database connectivity before retrying.")
    raise SystemExit(1)
finally:
    session.close()