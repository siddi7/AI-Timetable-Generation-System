from typing import Any, Dict, List, Optional, Union

from sqlalchemy import and_, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.crud.base import CRUDBase
from app.models.role import Role, UserRole
from app.schemas.role import RoleCreate, RoleUpdate, PermissionUpdate


class CRUDRole(CRUDBase[Role, RoleCreate, RoleUpdate]):
    """
    CRUD operations for Role model with additional permission management.
    """
    
    async def get_by_name(self, db: AsyncSession, *, name: str) -> Optional[Role]:
        """
        Get a role by name (case-insensitive).
        """
        result = await db.execute(
            select(Role).where(Role.name.ilike(name))
        )
        return result.scalars().first()
    
    async def get_by_name_or_id(
        self, db: AsyncSession, *, name_or_id: Union[str, int]
    ) -> Optional[Role]:
        """
        Get a role by name or ID.
        """
        # Check if it's a valid UUID
        try:
            import uuid
            uuid.UUID(str(name_or_id))
            # It's a valid UUID, try to get by ID
            role = await self.get(db, id=name_or_id)
            if role:
                return role
        except (ValueError, AttributeError):
            pass
            
        # If not found by ID or not a valid UUID, try by name
        return await self.get_by_name(db, name=str(name_or_id))
    
    async def create_with_permissions(
        self, db: AsyncSession, *, obj_in: RoleCreate
    ) -> Role:
        """
        Create a new role with permissions.
        """
        db_obj = Role(
            name=obj_in.name,
            description=obj_in.description,
            permissions=obj_in.permissions or [],
            is_active=obj_in.is_active if hasattr(obj_in, 'is_active') else True,
        )
        db.add(db_obj)
        await db.commit()
        await db.refresh(db_obj)
        return db_obj
    
    async def update_permissions(
        self, 
        db: AsyncSession, 
        *, 
        db_obj: Role, 
        obj_in: Union[PermissionUpdate, Dict[str, Any]]
    ) -> Role:
        """
        Update role permissions.
        """
        if isinstance(obj_in, dict):
            update_data = obj_in
        else:
            update_data = obj_in.dict(exclude_unset=True)
            
        # Handle permission updates
        if "permissions" in update_data:
            db_obj.permissions = update_data["permissions"]
            
        # Update other fields if needed
        if "description" in update_data:
            db_obj.description = update_data["description"]
            
        if "is_active" in update_data:
            db_obj.is_active = update_data["is_active"]
            
        db.add(db_obj)
        await db.commit()
        await db.refresh(db_obj)
        return db_obj
    
    async def add_permission(
        self, 
        db: AsyncSession, 
        *, 
        role_id: str, 
        permission: str
    ) -> Optional[Role]:
        """
        Add a permission to a role.
        """
        role = await self.get(db, id=role_id)
        if not role:
            return None
            
        if not role.permissions:
            role.permissions = []
            
        if permission not in role.permissions:
            role.permissions.append(permission)
            db.add(role)
            await db.commit()
            await db.refresh(role)
            
        return role
    
    async def remove_permission(
        self, 
        db: AsyncSession, 
        *, 
        role_id: str, 
        permission: str
    ) -> Optional[Role]:
        """
        Remove a permission from a role.
        """
        role = await self.get(db, id=role_id)
        if not role or not role.permissions:
            return role
            
        if permission in role.permissions:
            role.permissions.remove(permission)
            db.add(role)
            await db.commit()
            await db.refresh(role)
            
        return role
    
    async def has_permission(
        self, 
        db: AsyncSession, 
        *, 
        role_id: str, 
        permission: str
    ) -> bool:
        """
        Check if a role has a specific permission.
        """
        role = await self.get(db, id=role_id)
        if not role or not role.permissions:
            return False
            
        return permission in role.permissions
    
    async def get_users_with_role(
        self, 
        db: AsyncSession, 
        *, 
        role_id: str,
        skip: int = 0, 
        limit: int = 100,
        include_inactive: bool = False
    ) -> List[UserRole]:
        """
        Get all users with a specific role.
        """
        query = (
            select(UserRole)
            .where(UserRole.role_id == role_id)
            .offset(skip)
            .limit(limit)
        )
        
        if not include_inactive:
            query = query.where(UserRole.is_active == True)
            
        result = await db.execute(query)
        return result.scalars().all()
    
    async def get_active_roles(
        self, 
        db: AsyncSession, 
        *, 
        skip: int = 0, 
        limit: int = 100
    ) -> List[Role]:
        """
        Get all active roles.
        """
        result = await db.execute(
            select(Role)
            .where(Role.is_active == True)
            .offset(skip)
            .limit(limit)
            .order_by(Role.name)
        )
        return result.scalars().all()
    
    async def get_roles_for_user(
        self, 
        db: AsyncSession, 
        *, 
        user_id: str,
        include_inactive: bool = False
    ) -> List[Role]:
        """
        Get all roles assigned to a user.
        """
        query = (
            select(Role)
            .join(UserRole, Role.id == UserRole.role_id)
            .where(UserRole.user_id == user_id)
        )
        
        if not include_inactive:
            query = query.where(and_(
                Role.is_active == True,
                UserRole.is_active == True
            ))
            
        result = await db.execute(query)
        return result.scalars().all()
    
    async def get_permissions_for_user(
        self, 
        db: AsyncSession, 
        *, 
        user_id: str,
        include_inactive: bool = False
    ) -> List[str]:
        """
        Get all permissions for a user across all their roles.
        """
        roles = await self.get_roles_for_user(
            db, 
            user_id=user_id, 
            include_inactive=include_inactive
        )
        
        permissions = set()
        for role in roles:
            if role.permissions:
                permissions.update(role.permissions)
                
        return list(permissions)
    
    async def user_has_any_permission(
        self, 
        db: AsyncSession, 
        *, 
        user_id: str, 
        permissions: List[str],
        require_all: bool = False
    ) -> bool:
        """
        Check if a user has any or all of the specified permissions.
        
        Args:
            db: Database session
            user_id: ID of the user to check
            permissions: List of permissions to check
            require_all: If True, user must have all permissions; if False, any permission is sufficient
            
        Returns:
            bool: True if user has the required permissions, False otherwise
        """
        if not permissions:
            return True
            
        user_permissions = await self.get_permissions_for_user(db, user_id=user_id)
        
        if require_all:
            return all(perm in user_permissions for perm in permissions)
        else:
            return any(perm in user_permissions for perm in permissions)


# Create a singleton instance
role = CRUDRole(Role)
