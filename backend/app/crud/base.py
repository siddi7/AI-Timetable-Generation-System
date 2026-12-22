from typing import Any, Dict, Generic, List, Optional, Type, TypeVar, Union

from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import Base

ModelType = TypeVar("ModelType", bound=Base)
CreateSchemaType = TypeVar("CreateSchemaType", bound=BaseModel)
UpdateSchemaType = TypeVar("UpdateSchemaType", bound=BaseModel)


class CRUDBase(Generic[ModelType, CreateSchemaType, UpdateSchemaType]):
    """
    Base class for CRUD operations on SQLAlchemy models.
    
    Args:
        model: A SQLAlchemy model class
    """
    
    def __init__(self, model: Type[ModelType]):
        self.model = model
    
    async def get(self, db: AsyncSession, id: Any) -> Optional[ModelType]:
        """
        Get a single record by ID.
        
        Args:
            db: Database session
            id: ID of the record to retrieve
            
        Returns:
            The model instance if found, None otherwise
        """
        result = await db.execute(
            select(self.model).where(self.model.id == id)
        )
        return result.scalars().first()
    
    async def get_multi(
        self, db: AsyncSession, *, skip: int = 0, limit: int = 100
    ) -> List[ModelType]:
        """
        Get multiple records with pagination.
        
        Args:
            db: Database session
            skip: Number of records to skip
            limit: Maximum number of records to return
            
        Returns:
            List of model instances
        """
        result = await db.execute(
            select(self.model).offset(skip).limit(limit).order_by(self.model.id)
        )
        return result.scalars().all()
    
    async def create(self, db: AsyncSession, *, obj_in: CreateSchemaType) -> ModelType:
        """
        Create a new record.
        
        Args:
            db: Database session
            obj_in: Pydantic model with data to create
            
        Returns:
            The created model instance
        """
        obj_in_data = jsonable_encoder(obj_in)
        db_obj = self.model(**obj_in_data)  # type: ignore
        db.add(db_obj)
        await db.commit()
        await db.refresh(db_obj)
        return db_obj
    
    async def update(
        self, 
        db: AsyncSession, 
        *, 
        db_obj: ModelType, 
        obj_in: Union[UpdateSchemaType, Dict[str, Any]]
    ) -> ModelType:
        """
        Update a record.
        
        Args:
            db: Database session
            db_obj: Database model instance to update
            obj_in: Pydantic model or dict with data to update
            
        Returns:
            The updated model instance
        """
        obj_data = jsonable_encoder(db_obj)
        
        if isinstance(obj_in, dict):
            update_data = obj_in
        else:
            update_data = obj_in.dict(exclude_unset=True)
        
        for field in obj_data:
            if field in update_data:
                setattr(db_obj, field, update_data[field])
        
        db.add(db_obj)
        await db.commit()
        await db.refresh(db_obj)
        return db_obj
    
    async def remove(self, db: AsyncSession, *, id: Any) -> Optional[ModelType]:
        """
        Remove a record by ID.
        
        Args:
            db: Database session
            id: ID of the record to remove
            
        Returns:
            The removed model instance if found, None otherwise
        """
        obj = await self.get(db, id)
        if obj:
            await db.delete(obj)
            await db.commit()
        return obj
    
    async def get_by_field(
        self, 
        db: AsyncSession, 
        *, 
        field: str, 
        value: Any,
        case_sensitive: bool = True
    ) -> Optional[ModelType]:
        """
        Get a record by a specific field value.
        
        Args:
            db: Database session
            field: Name of the field to filter by
            value: Value to filter by
            case_sensitive: Whether the filter should be case-sensitive
            
        Returns:
            The model instance if found, None otherwise
        """
        if not hasattr(self.model, field):
            raise ValueError(f"Model {self.model.__name__} has no field '{field}'")
        
        column = getattr(self.model, field)
        
        if not case_sensitive and isinstance(value, str):
            from sqlalchemy import func
            column = func.lower(column)
            value = value.lower()
        
        result = await db.execute(
            select(self.model).where(column == value)
        )
        return result.scalars().first()
    
    async def get_multi_by_field(
        self, 
        db: AsyncSession, 
        *, 
        field: str, 
        value: Any,
        skip: int = 0, 
        limit: int = 100,
        case_sensitive: bool = True
    ) -> List[ModelType]:
        """
        Get multiple records by a specific field value with pagination.
        
        Args:
            db: Database session
            field: Name of the field to filter by
            value: Value to filter by
            skip: Number of records to skip
            limit: Maximum number of records to return
            case_sensitive: Whether the filter should be case-sensitive
            
        Returns:
            List of model instances
        """
        if not hasattr(self.model, field):
            raise ValueError(f"Model {self.model.__name__} has no field '{field}'")
        
        column = getattr(self.model, field)
        
        if not case_sensitive and isinstance(value, str):
            from sqlalchemy import func
            column = func.lower(column)
            value = value.lower()
        
        result = await db.execute(
            select(self.model)
            .where(column == value)
            .offset(skip)
            .limit(limit)
            .order_by(self.model.id)
        )
        return result.scalars().all()
    
    async def get_multi_by_filters(
        self, 
        db: AsyncSession, 
        *, 
        filters: Dict[str, Any],
        skip: int = 0, 
        limit: int = 100
    ) -> List[ModelType]:
        """
        Get multiple records by multiple field filters with pagination.
        
        Args:
            db: Database session
            filters: Dictionary of field-value pairs to filter by
            skip: Number of records to skip
            limit: Maximum number of records to return
            
        Returns:
            List of model instances
        """
        stmt = select(self.model)
        
        for field, value in filters.items():
            if hasattr(self.model, field):
                column = getattr(self.model, field)
                stmt = stmt.where(column == value)
        
        stmt = stmt.offset(skip).limit(limit).order_by(self.model.id)
        
        result = await db.execute(stmt)
        return result.scalars().all()
    
    async def count(self, db: AsyncSession) -> int:
        """
        Count the total number of records.
        
        Args:
            db: Database session
            
        Returns:
            Total number of records
        """
        result = await db.execute(select([func.count()]).select_from(self.model))
        return result.scalar()
    
    async def exists(self, db: AsyncSession, *, id: Any) -> bool:
        """
        Check if a record with the given ID exists.
        
        Args:
            db: Database session
            id: ID to check
            
        Returns:
            True if exists, False otherwise
        """
        result = await db.execute(
            select([func.count()])
            .select_from(self.model)
            .where(self.model.id == id)
        )
        return result.scalar() > 0
