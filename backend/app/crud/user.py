from typing import Any, Dict, List, Optional, Union

from sqlalchemy import and_, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.core.security import get_password_hash, verify_password
from app.crud.base import CRUDBase
from app.models.user import User, UserRole
from app.schemas.user import UserCreate, UserUpdate, UserRoleCreate, UserRoleUpdate


class CRUDUser(CRUDBase[User, UserCreate, UserUpdate]):
    """
    CRUD operations for User model with additional authentication methods.
    """
    
    async def get_by_email(self, db: AsyncSession, *, email: str) -> Optional[User]:
        """
        Get a user by email (case-insensitive).
        """
        result = await db.execute(
            select(User).where(User.email.ilike(email))
        )
        return result.scalars().first()
    
    async def get_by_phone(self, db: AsyncSession, *, phone: str) -> Optional[User]:
        """
        Get a user by phone number.
        """
        return await self.get_by_field(db, field="phone", value=phone)
    
    async def create(self, db: AsyncSession, *, obj_in: UserCreate) -> User:
        """
        Create a new user with hashed password.
        """
        db_obj = User(
            email=obj_in.email,
            hashed_password=get_password_hash(obj_in.password),
            first_name=obj_in.first_name,
            last_name=obj_in.last_name,
            phone=obj_in.phone,
            is_active=obj_in.is_active if hasattr(obj_in, 'is_active') else True,
            is_verified=obj_in.is_verified if hasattr(obj_in, 'is_verified') else False,
            is_superuser=obj_in.is_superuser if hasattr(obj_in, 'is_superuser') else False,
        )
        db.add(db_obj)
        await db.commit()
        await db.refresh(db_obj)
        return db_obj
    
    async def update(
        self, db: AsyncSession, *, db_obj: User, obj_in: Union[UserUpdate, Dict[str, Any]]
    ) -> User:
        """
        Update a user, including password if provided.
        """
        if isinstance(obj_in, dict):
            update_data = obj_in
        else:
            update_data = obj_in.dict(exclude_unset=True)
            
        if "password" in update_data:
            hashed_password = get_password_hash(update_data["password"])
            del update_data["password"]
            update_data["hashed_password"] = hashed_password
            
        return await super().update(db, db_obj=db_obj, obj_in=update_data)
    
    async def authenticate(
        self, db: AsyncSession, *, email: str, password: str
    ) -> Optional[User]:
        """
        Authenticate a user by email and password.
        """
        user = await self.get_by_email(db, email=email)
        if not user:
            return None
        if not verify_password(password, user.hashed_password):
            return None
        return user
    
    def is_active(self, user: User) -> bool:
        """Check if the user is active."""
        return user.is_active
    
    def is_superuser(self, user: User) -> bool:
        """Check if the user is a superuser."""
        return user.is_superuser
    
    async def assign_role(
        self, 
        db: AsyncSession, 
        *, 
        user_id: str, 
        role_id: str,
        context_id: Optional[str] = None,
        context_type: Optional[str] = None
    ) -> UserRole:
        """
        Assign a role to a user with optional context.
        """
        # Check if the role is already assigned
        existing = await db.execute(
            select(UserRole).where(
                and_(
                    UserRole.user_id == user_id,
                    UserRole.role_id == role_id,
                    UserRole.context_id == context_id,
                    UserRole.context_type == context_type
                )
            )
        )
        existing_role = existing.scalars().first()
        
        if existing_role:
            # Role already exists, just ensure it's active
            if not existing_role.is_active:
                existing_role.is_active = True
                db.add(existing_role)
                await db.commit()
                await db.refresh(existing_role)
            return existing_role
        
        # Create new user role
        user_role = UserRole(
            user_id=user_id,
            role_id=role_id,
            context_id=context_id,
            context_type=context_type,
            is_active=True
        )
        db.add(user_role)
        await db.commit()
        await db.refresh(user_role)
        return user_role
    
    async def revoke_role(
        self, 
        db: AsyncSession, 
        *, 
        user_id: str, 
        role_id: str,
        context_id: Optional[str] = None,
        context_type: Optional[str] = None
    ) -> Optional[UserRole]:
        """
        Revoke a role from a user.
        """
        result = await db.execute(
            select(UserRole).where(
                and_(
                    UserRole.user_id == user_id,
                    UserRole.role_id == role_id,
                    (UserRole.context_id == context_id) if context_id else (UserRole.context_id.is_(None)),
                    (UserRole.context_type == context_type) if context_type else (UserRole.context_type.is_(None))
                )
            )
        )
        user_role = result.scalars().first()
        
        if user_role:
            # Soft delete by setting is_active to False
            user_role.is_active = False
            db.add(user_role)
            await db.commit()
            await db.refresh(user_role)
            
        return user_role
    
    async def get_user_roles(
        self, 
        db: AsyncSession, 
        *, 
        user_id: str,
        include_inactive: bool = False
    ) -> List[UserRole]:
        """
        Get all roles assigned to a user.
        """
        query = select(UserRole).where(UserRole.user_id == user_id)
        
        if not include_inactive:
            query = query.where(UserRole.is_active == True)
            
        result = await db.execute(query)
        return result.scalars().all()
    
    async def has_role(
        self, 
        db: AsyncSession, 
        *, 
        user_id: str, 
        role_name: str,
        context_id: Optional[str] = None
    ) -> bool:
        """
        Check if a user has a specific role.
        """
        from app.crud.role import role
        
        # Get the role ID
        role_obj = await role.get_by_name(db, name=role_name)
        if not role_obj:
            return False
            
        # Check if user has this role
        query = select(UserRole).where(
            and_(
                UserRole.user_id == user_id,
                UserRole.role_id == role_obj.id,
                UserRole.is_active == True
            )
        )
        
        if context_id is not None:
            query = query.where(UserRole.context_id == context_id)
            
        result = await db.execute(query)
        return result.scalars().first() is not None
    
    async def get_users_with_role(
        self,
        db: AsyncSession,
        *,
        role_name: str,
        context_id: Optional[str] = None,
        skip: int = 0,
        limit: int = 100
    ) -> List[User]:
        """
        Get all users with a specific role.
        """
        from app.crud.role import role
        
        # Get the role ID
        role_obj = await role.get_by_name(db, name=role_name)
        if not role_obj:
            return []
            
        # Build the query
        query = (
            select(User)
            .join(UserRole, User.id == UserRole.user_id)
            .where(
                and_(
                    UserRole.role_id == role_obj.id,
                    UserRole.is_active == True,
                    User.is_active == True
                )
            )
            .offset(skip)
            .limit(limit)
        )
        
        if context_id is not None:
            query = query.where(UserRole.context_id == context_id)
            
        result = await db.execute(query)
        return result.scalars().all()


# Create a singleton instance
user = CRUDUser(User)
