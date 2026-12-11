from fastapi.security import OAuth2PasswordBearer
from fastapi import Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sqlalchemy.future import select

from config import get_jwt_auth_manager
from database import get_db, UserGroupEnum, User
from exceptions import BaseSecurityError
from security.interfaces import JWTAuthManagerInterface

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/accounts/login/")


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
    jwt_manager: JWTAuthManagerInterface = Depends(get_jwt_auth_manager),
):
    try:
        payload = jwt_manager.decode_access_token(token)
        user_id = payload.get("user_id")
        if user_id is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    except BaseSecurityError as error:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(error))

    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is not activated.",
        )

    return user


def require_group(allowed: list[UserGroupEnum]):
    async def checker(
        user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db)
    ):
        user_with_group = await db.scalar(
            select(User)
            .options(selectinload(User.group))
            .where(User.id == user.id)
        )

        if user_with_group.group.name not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient access rights"
            )

        return user_with_group
    return checker


require_admin = require_group([UserGroupEnum.ADMIN])
require_moderator = require_group([UserGroupEnum.MODERATOR])
require_staff = require_group([UserGroupEnum.ADMIN, UserGroupEnum.MODERATOR])
