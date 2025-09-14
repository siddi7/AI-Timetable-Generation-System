from typing import Generator, Optional, List, Dict, Any

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import jwt
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app import crud, models, schemas
from app.core import security
from app.core.config import settings
from app.db.session import SessionLocal
from app.schemas.token import TokenPayload

# OAuth2 scheme for token authentication
reusable_oauth2 = OAuth2PasswordBearer(
    tokenUrl=f"{settings.API_V1_STR}/auth/login/access-token"
)


async def get_db() -> Generator:
    """
    Dependency that provides a database session.
    """
    async with SessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception as e:
            await session.rollback()
            raise e
        finally:
            await session.close()


async def get_current_user(
    db: AsyncSession = Depends(get_db), token: str = Depends(reusable_oauth2)
) -> models.User:
    """
    Get the current user from the token.
    """
    try:
        payload = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[settings.JWT_ALGORITHM]
        )
        token_data = TokenPayload(**payload)
    except (jwt.JWTError, ValidationError) as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Could not validate credentials",
        ) from e
    
    user = await crud.user.get(db, id=token_data.sub)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    return user


async def get_current_active_user(
    current_user: models.User = Depends(get_current_user),
) -> models.User:
    """
    Get the current active user.
    """
    if not crud.user.is_active(current_user):
        raise HTTPException(status_code=400, detail="Inactive user")
    return current_user


async def get_current_active_superuser(
    current_user: models.User = Depends(get_current_user),
) -> models.User:
    """
    Get the current active superuser.
    """
    if not crud.user.is_superuser(current_user):
        raise HTTPException(
            status_code=400, detail="The user doesn't have enough privileges"
        )
    return current_user


class RoleChecker:
    """
    Dependency class to check user roles and permissions.
    """
    
    def __init__(self, allowed_roles: Optional[List[str]] = None, 
                 required_permissions: Optional[List[str]] = None):
        self.allowed_roles = allowed_roles or []
        self.required_permissions = required_permissions or []
    
    async def __call__(
        self, 
        current_user: models.User = Depends(get_current_active_user),
        db: AsyncSession = Depends(get_db)
    ) -> models.User:
        """
        Check if the current user has the required roles and permissions.
        """
        # Superusers have all permissions
        if current_user.is_superuser:
            return current_user
        
        # Get user's roles
        user_roles = await crud.user_role.get_user_roles(db, user_id=current_user.id)
        role_names = [role.name for role in user_roles if role.is_active]
        
        # Check if user has any of the allowed roles
        if self.allowed_roles and not any(role in role_names for role in self.allowed_roles):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Operation not permitted. Required roles: {', '.join(self.allowed_roles)}"
            )
        
        # Check if user has all required permissions
        if self.required_permissions:
            user_permissions = set()
            for role in user_roles:
                if role.permissions:
                    user_permissions.update(role.permissions)
            
            missing_permissions = [
                perm for perm in self.required_permissions 
                if perm not in user_permissions
            ]
            
            if missing_permissions:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Missing required permissions: {', '.join(missing_permissions)}"
                )
        
        return current_user


# Common role checkers
is_admin = RoleChecker(allowed_roles=["admin"])
is_faculty = RoleChecker(allowed_roles=["faculty"])
is_student = RoleChecker(allowed_roles=["student"])


def get_role_checker(
    allowed_roles: Optional[List[str]] = None,
    required_permissions: Optional[List[str]] = None
) -> RoleChecker:
    """
    Factory function to create a role checker with the specified roles and permissions.
    """
    return RoleChecker(allowed_roles=allowed_roles, required_permissions=required_permissions)


class ContextRoleChecker(RoleChecker):
    """
    Extended role checker that also verifies context-specific permissions.
    """
    
    def __init__(
        self, 
        context_type: str,
        context_id_param: str,
        allowed_roles: Optional[List[str]] = None, 
        required_permissions: Optional[List[str]] = None
    ):
        super().__init__(allowed_roles, required_permissions)
        self.context_type = context_type
        self.context_id_param = context_id_param
    
    async def __call__(
        self, 
        current_user: models.User = Depends(get_current_active_user),
        db: AsyncSession = Depends(get_db),
        **path_params: Dict[str, Any]
    ) -> models.User:
        """
        Check if the current user has the required roles and permissions in the given context.
        """
        # First check global permissions
        await super().__call__(current_user, db)
        
        # Get context ID from path parameters
        context_id = path_params.get(self.context_id_param)
        if not context_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Missing {self.context_id_param} in path"
            )
        
        # Check if user has access to the specific context
        has_context_access = await crud.user_role.has_context_access(
            db, 
            user_id=current_user.id,
            context_type=self.context_type,
            context_id=context_id
        )
        
        if not has_context_access:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access to {self.context_type} {context_id} not permitted"
            )
        
        return current_user
