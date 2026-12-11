import asyncio

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from config import get_settings
from database import User, UserGroup, UserGroupEnum, get_db_contextmanager


async def ensure_initial_admin(db_session: AsyncSession) -> bool:
    """
    Create the initial administrator when the database has none.

    Looks up a user in the admin group. If such a user already exists, the
    database is left unchanged. Otherwise an active admin is created from
    INITIAL_ADMIN_EMAIL and INITIAL_ADMIN_PASSWORD.

    Returns True when a new administrator was created.
    """
    settings = get_settings()

    group_result = await db_session.execute(
        select(UserGroup).where(UserGroup.name == UserGroupEnum.ADMIN)
    )
    admin_group = group_result.scalars().first()
    if admin_group is None:
        admin_group = UserGroup(name=UserGroupEnum.ADMIN)
        db_session.add(admin_group)
        await db_session.flush()

    admin_result = await db_session.execute(
        select(User.id).where(User.group_id == admin_group.id).limit(1)
    )
    if admin_result.scalar() is not None:
        print("Admin already exists. Skipping initial administrator creation.")
        return False

    admin = User.create(
        email=settings.INITIAL_ADMIN_EMAIL,
        raw_password=settings.INITIAL_ADMIN_PASSWORD,
        group_id=admin_group.id,
    )
    admin.is_active = True
    db_session.add(admin)

    try:
        await db_session.commit()
    except IntegrityError:
        await db_session.rollback()
        print(
            "Initial administrator was not created because of a uniqueness conflict. "
            "Existing data was not changed."
        )
        return False
    except SQLAlchemyError:
        await db_session.rollback()
        raise

    print(f"Initial administrator created: {settings.INITIAL_ADMIN_EMAIL}")
    return True


async def main() -> None:
    async with get_db_contextmanager() as db_session:
        await ensure_initial_admin(db_session)


if __name__ == "__main__":
    asyncio.run(main())
