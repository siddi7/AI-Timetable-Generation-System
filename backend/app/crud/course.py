from datetime import datetime
from typing import Any, Dict, List, Optional, Union, Tuple

from sqlalchemy import and_, or_, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload, joinedload

from app.crud.base import CRUDBase
from app.models.course import Course, CoursePrerequisite, CourseProgramMapping, FacultyCourseAssignment
from app.models.program import Program
from app.models.faculty import Faculty
from app.schemas.course import (
    CourseCreate, 
    CourseUpdate, 
    CoursePrerequisiteCreate,
    CourseProgramMappingCreate
)

class CRUDCourse(CRUDBase[Course, CourseCreate, CourseUpdate]):
    """
    CRUD operations for Course model with additional methods for course management.
    """
    
    async def get_by_code(self, db: AsyncSession, *, code: str) -> Optional[Course]:
        """
        Get a course by its code (case-insensitive).
        """
        result = await db.execute(
            select(Course).where(func.lower(Course.code) == func.lower(code))
        )
        return result.scalars().first()
    
    async def get_with_details(
        self, 
        db: AsyncSession, 
        *, 
        id: str,
        include_programs: bool = True,
        include_prerequisites: bool = True,
        include_faculty: bool = True
    ) -> Optional[Course]:
        """
        Get a course with related data (programs, prerequisites, faculty).
        """
        query = select(Course).where(Course.id == id)
        
        # Eager load related data based on parameters
        if include_programs:
            query = query.options(
                selectinload(Course.program_mappings)
                .joinedload(CourseProgramMapping.program)
            )
        
        if include_prerequisites:
            query = query.options(
                selectinload(Course.prerequisites)
                .joinedload(CoursePrerequisite.prerequisite_course)
            )
        
        if include_faculty:
            query = query.options(
                selectinload(Course.faculty_assignments)
                .joinedload(FacultyCourseAssignment.faculty)
            )
        
        result = await db.execute(query)
        return result.scalars().first()
    
    async def get_multi_by_program(
        self, 
        db: AsyncSession, 
        *, 
        program_id: str,
        semester: Optional[int] = None,
        skip: int = 0, 
        limit: int = 100
    ) -> List[Course]:
        """
        Get all courses in a specific program, optionally filtered by semester.
        """
        query = (
            select(Course)
            .join(CourseProgramMapping, Course.id == CourseProgramMapping.course_id)
            .where(CourseProgramMapping.program_id == program_id)
            .offset(skip)
            .limit(limit)
            .order_by(
                CourseProgramMapping.semester,
                Course.code
            )
        )
        
        if semester is not None:
            query = query.where(CourseProgramMapping.semester == semester)
            
        result = await db.execute(query)
        return result.scalars().all()
    
    async def get_multi_by_faculty(
        self,
        db: AsyncSession,
        *,
        faculty_id: str,
        is_active: bool = True,
        skip: int = 0,
        limit: int = 100
    ) -> List[Course]:
        """
        Get all courses assigned to a specific faculty member.
        """
        query = (
            select(Course)
            .join(FacultyCourseAssignment, Course.id == FacultyCourseAssignment.course_id)
            .where(FacultyCourseAssignment.faculty_id == faculty_id)
            .offset(skip)
            .limit(limit)
            .order_by(Course.code)
        )
        
        if is_active:
            query = query.where(FacultyCourseAssignment.is_active == True)
            
        result = await db.execute(query)
        return result.scalars().all()
    
    async def add_prerequisite(
        self,
        db: AsyncSession,
        *,
        course_id: str,
        prerequisite_course_id: str,
        is_mandatory: bool = True
    ) -> CoursePrerequisite:
        """
        Add a prerequisite to a course.
        """
        # Check if prerequisite already exists
        existing = await db.execute(
            select(CoursePrerequisite).where(
                and_(
                    CoursePrerequisite.course_id == course_id,
                    CoursePrerequisite.prerequisite_course_id == prerequisite_course_id
                )
            )
        )
        
        if existing.scalars().first():
            raise ValueError("This prerequisite already exists for the course")
        
        # Create new prerequisite
        db_obj = CoursePrerequisite(
            course_id=course_id,
            prerequisite_course_id=prerequisite_course_id,
            is_mandatory=is_mandatory
        )
        
        db.add(db_obj)
        await db.commit()
        await db.refresh(db_obj)
        return db_obj
    
    async def remove_prerequisite(
        self,
        db: AsyncSession,
        *,
        course_id: str,
        prerequisite_course_id: str
    ) -> bool:
        """
        Remove a prerequisite from a course.
        """
        result = await db.execute(
            select(CoursePrerequisite).where(
                and_(
                    CoursePrerequisite.course_id == course_id,
                    CoursePrerequisite.prerequisite_course_id == prerequisite_course_id
                )
            )
        )
        
        prerequisite = result.scalars().first()
        if prerequisite:
            await db.delete(prerequisite)
            await db.commit()
            return True
            
        return False
    
    async def map_to_program(
        self,
        db: AsyncSession,
        *,
        course_id: str,
        program_id: str,
        semester: int,
        is_core: bool = True,
        credits: Optional[float] = None
    ) -> CourseProgramMapping:
        """
        Map a course to a program with semester and credit information.
        """
        # Check if mapping already exists
        existing = await db.execute(
            select(CourseProgramMapping).where(
                and_(
                    CourseProgramMapping.course_id == course_id,
                    CourseProgramMapping.program_id == program_id
                )
            )
        )
        
        if existing.scalars().first():
            raise ValueError("This course is already mapped to the program")
        
        # Get course to set default credits if not provided
        if credits is None:
            course = await self.get(db, id=course_id)
            if not course:
                raise ValueError("Course not found")
            credits = course.credits
        
        # Create new mapping
        mapping = CourseProgramMapping(
            course_id=course_id,
            program_id=program_id,
            semester=semester,
            is_core=is_core,
            credits=credits
        )
        
        db.add(mapping)
        await db.commit()
        await db.refresh(mapping)
        return mapping
    
    async def assign_faculty(
        self,
        db: AsyncSession,
        *,
        course_id: str,
        faculty_id: str,
        is_primary: bool = False,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> FacultyCourseAssignment:
        """
        Assign a faculty member to a course.
        """
        # Check if assignment already exists
        existing = await db.execute(
            select(FacultyCourseAssignment).where(
                and_(
                    FacultyCourseAssignment.course_id == course_id,
                    FacultyCourseAssignment.faculty_id == faculty_id,
                    FacultyCourseAssignment.is_active == True
                )
            )
        )
        
        if existing.scalars().first():
            raise ValueError("This faculty is already assigned to the course")
        
        # Create new assignment
        assignment = FacultyCourseAssignment(
            course_id=course_id,
            faculty_id=faculty_id,
            is_primary=is_primary,
            start_date=start_date or datetime.utcnow(),
            end_date=end_date,
            is_active=True
        )
        
        db.add(assignment)
        await db.commit()
        await db.refresh(assignment)
        return assignment
    
    async def remove_faculty_assignment(
        self,
        db: AsyncSession,
        *,
        course_id: str,
        faculty_id: str
    ) -> bool:
        """
        Remove a faculty assignment from a course (soft delete).
        """
        result = await db.execute(
            select(FacultyCourseAssignment).where(
                and_(
                    FacultyCourseAssignment.course_id == course_id,
                    FacultyCourseAssignment.faculty_id == faculty_id,
                    FacultyCourseAssignment.is_active == True
                )
            )
        )
        
        assignment = result.scalars().first()
        if assignment:
            assignment.is_active = False
            assignment.end_date = datetime.utcnow()
            db.add(assignment)
            await db.commit()
            return True
            
        return False
    
    async def search_courses(
        self,
        db: AsyncSession,
        *,
        query: str,
        program_id: Optional[str] = None,
        semester: Optional[int] = None,
        skip: int = 0,
        limit: int = 100
    ) -> List[Course]:
        """
        Search for courses by code or name, optionally filtered by program and semester.
        """
        search = f"%{query}%"
        
        # Base query
        stmt = select(Course).where(
            or_(
                Course.code.ilike(search),
                Course.name.ilike(search),
                Course.description.ilike(search)
            )
        )
        
        # Apply program filter if provided
        if program_id:
            stmt = stmt.join(
                CourseProgramMapping,
                Course.id == CourseProgramMapping.course_id
            ).where(CourseProgramMapping.program_id == program_id)
            
            if semester is not None:
                stmt = stmt.where(CourseProgramMapping.semester == semester)
        
        # Apply pagination and ordering
        stmt = stmt.offset(skip).limit(limit).order_by(Course.code)
        
        result = await db.execute(stmt)
        return result.scalars().all()
    
    async def get_course_statistics(
        self,
        db: AsyncSession,
        *,
        program_id: Optional[str] = None,
        semester: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Get statistics about courses, optionally filtered by program and semester.
        """
        # Base query for course count
        query = select(func.count(Course.id))
        
        # Apply filters
        if program_id or semester is not None:
            query = query.join(
                CourseProgramMapping,
                Course.id == CourseProgramMapping.course_id
            )
            
            if program_id:
                query = query.where(CourseProgramMapping.program_id == program_id)
                
            if semester is not None:
                query = query.where(CourseProgramMapping.semester == semester)
        
        # Execute count query
        total_courses = (await db.execute(query)).scalar() or 0
        
        # Get courses by type if program is specified
        courses_by_type = {}
        if program_id:
            type_query = (
                select(
                    Course.course_type,
                    func.count(Course.id).label('count')
                )
                .join(
                    CourseProgramMapping,
                    Course.id == CourseProgramMapping.course_id
                )
                .where(CourseProgramMapping.program_id == program_id)
                .group_by(Course.course_type)
            )
            
            if semester is not None:
                type_query = type_query.where(CourseProgramMapping.semester == semester)
            
            type_result = await db.execute(type_query)
            courses_by_type = dict(type_result.all())
        
        return {
            'total_courses': total_courses,
            'courses_by_type': courses_by_type,
            'program_id': program_id,
            'semester': semester
        }


# Create a singleton instance
course = CRUDCourse(Course)
