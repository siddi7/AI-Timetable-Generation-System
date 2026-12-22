from typing import Any, Dict, List, Optional, Union
from datetime import datetime, time, date

from sqlalchemy import and_, case, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload, joinedload

from app.crud.base import CRUDBase
from app.models.faculty import Faculty, FacultyAvailability, FacultyCourseAssignment, FacultyLeave
from app.models.course import Course, CourseProgramMapping
from app.models.program import Program
from app.schemas.faculty import (
    FacultyCreate, 
    FacultyUpdate, 
    FacultyAvailabilityCreate,
    FacultyLeaveCreate,
    FacultyWorkloadSummary
)

class CRUDFaculty(CRUDBase[Faculty, FacultyCreate, FacultyUpdate]):
    """
    CRUD operations for Faculty model with additional methods for faculty management.
    """
    
    async def get_by_employee_id(self, db: AsyncSession, *, employee_id: str) -> Optional[Faculty]:
        """
        Get a faculty member by employee ID (case-insensitive).
        """
        result = await db.execute(
            select(Faculty).where(func.lower(Faculty.employee_id) == func.lower(employee_id))
        )
        return result.scalars().first()
    
    async def get_by_email(self, db: AsyncSession, *, email: str) -> Optional[Faculty]:
        """
        Get a faculty member by email (case-insensitive).
        """
        result = await db.execute(
            select(Faculty).where(func.lower(Faculty.email) == func.lower(email))
        )
        return result.scalars().first()
    
    async def get_with_details(
        self, 
        db: AsyncSession, 
        *, 
        id: str,
        include_assignments: bool = True,
        include_availability: bool = True,
        include_leaves: bool = False
    ) -> Optional[Faculty]:
        """
        Get a faculty member with related data (assignments, availability, leaves).
        """
        query = select(Faculty).where(Faculty.id == id)
        
        # Eager load related data based on parameters
        if include_assignments:
            query = query.options(
                selectinload(Faculty.course_assignments)
                .joinedload(FacultyCourseAssignment.course)
            )
        
        if include_availability:
            query = query.options(
                selectinload(Faculty.availability)
            )
            
        if include_leaves:
            query = query.options(
                selectinload(Faculty.leaves)
            )
        
        result = await db.execute(query)
        return result.scalars().first()
    
    async def get_multi_by_department(
        self, 
        db: AsyncSession, 
        *, 
        department_id: str,
        is_active: bool = True,
        skip: int = 0, 
        limit: int = 100
    ) -> List[Faculty]:
        """
        Get all faculty members in a specific department.
        """
        query = (
            select(Faculty)
            .where(Faculty.department_id == department_id)
            .offset(skip)
            .limit(limit)
            .order_by(Faculty.last_name, Faculty.first_name)
        )
        
        if is_active is not None:
            query = query.where(Faculty.is_active == is_active)
            
        result = await db.execute(query)
        return result.scalars().all()
    
    async def get_available_faculty(
        self,
        db: AsyncSession,
        *,
        day_of_week: int,
        time_slot: time,
        exclude_faculty_ids: Optional[List[str]] = None,
        department_id: Optional[str] = None,
        skip: int = 0,
        limit: int = 100
    ) -> List[Faculty]:
        """
        Get faculty members available at a specific day and time.
        
        Args:
            day_of_week: 0-6 (Monday-Sunday)
            time_slot: Time to check availability
            exclude_faculty_ids: List of faculty IDs to exclude
            department_id: Filter by department
        """
        # Start with base query
        query = (
            select(Faculty)
            .join(
                FacultyAvailability,
                and_(
                    Faculty.id == FacultyAvailability.faculty_id,
                    FacultyAvailability.day_of_week == day_of_week,
                    FacultyAvailability.start_time <= time_slot,
                    FacultyAvailability.end_time > time_slot,
                    FacultyAvailability.is_available == True
                )
            )
            .where(Faculty.is_active == True)
            .group_by(Faculty.id)
            .offset(skip)
            .limit(limit)
            .order_by(Faculty.last_name, Faculty.first_name)
        )
        
        # Apply department filter if provided
        if department_id:
            query = query.where(Faculty.department_id == department_id)
            
        # Exclude specific faculty if needed
        if exclude_faculty_ids:
            query = query.where(Faculty.id.notin_(exclude_faculty_ids))
            
        # Exclude faculty on leave
        today = date.today()
        query = query.outerjoin(
            FacultyLeave,
            and_(
                Faculty.id == FacultyLeave.faculty_id,
                FacultyLeave.start_date <= today,
                FacultyLeave.end_date >= today,
                FacultyLeave.status == 'approved'
            )
        ).where(FacultyLeave.id.is_(None))
        
        result = await db.execute(query)
        return result.scalars().all()
    
    async def set_availability(
        self,
        db: AsyncSession,
        *,
        faculty_id: str,
        availability_in: List[FacultyAvailabilityCreate]
    ) -> List[FacultyAvailability]:
        """
        Set a faculty member's weekly availability.
        Removes existing availability and creates new entries.
        """
        # Remove existing availability
        await db.execute(
            FacultyAvailability.__table__.delete()
            .where(FacultyAvailability.faculty_id == faculty_id)
        )
        
        # Create new availability entries
        availability_objs = []
        for item in availability_in:
            db_obj = FacultyAvailability(
                faculty_id=faculty_id,
                day_of_week=item.day_of_week,
                start_time=item.start_time,
                end_time=item.end_time,
                is_available=item.is_available,
                notes=item.notes
            )
            availability_objs.append(db_obj)
            db.add(db_obj)
        
        await db.commit()
        
        # Refresh and return the created objects
        for obj in availability_objs:
            await db.refresh(obj)
            
        return availability_objs
    
    async def request_leave(
        self,
        db: AsyncSession,
        *,
        faculty_id: str,
        leave_in: FacultyLeaveCreate
    ) -> FacultyLeave:
        """
        Request leave for a faculty member.
        """
        # Check for overlapping leave requests
        overlapping = await db.execute(
            select(FacultyLeave).where(
                and_(
                    FacultyLeave.faculty_id == faculty_id,
                    or_(
                        and_(
                            FacultyLeave.start_date <= leave_in.end_date,
                            FacultyLeave.end_date >= leave_in.start_date
                        ),
                        and_(
                            FacultyLeave.start_date >= leave_in.start_date,
                            FacultyLeave.start_date <= leave_in.end_date
                        )
                    ),
                    FacultyLeave.status.in_(['pending', 'approved'])
                )
            )
        )
        
        if overlapping.scalars().first():
            raise ValueError("A leave request already exists for this date range")
        
        # Create new leave request
        db_obj = FacultyLeave(
            faculty_id=faculty_id,
            start_date=leave_in.start_date,
            end_date=leave_in.end_date,
            leave_type=leave_in.leave_type,
            reason=leave_in.reason,
            status='pending',  # Default status
            requested_at=datetime.utcnow()
        )
        
        db.add(db_obj)
        await db.commit()
        await db.refresh(db_obj)
        return db_obj
    
    async def update_leave_status(
        self,
        db: AsyncSession,
        *,
        leave_id: str,
        status: str,
        reviewed_by: str,
        comments: Optional[str] = None
    ) -> Optional[FacultyLeave]:
        """
        Update the status of a leave request.
        """
        result = await db.execute(
            select(FacultyLeave).where(FacultyLeave.id == leave_id)
        )
        leave = result.scalars().first()
        
        if not leave:
            return None
            
        leave.status = status
        leave.reviewed_by = reviewed_by
        leave.reviewed_at = datetime.utcnow()
        
        if comments:
            leave.comments = comments
            
        db.add(leave)
        await db.commit()
        await db.refresh(leave)
        return leave
    
    async def get_workload_summary(
        self,
        db: AsyncSession,
        *,
        faculty_id: str,
        semester_id: Optional[str] = None,
        academic_year: Optional[str] = None
    ) -> FacultyWorkloadSummary:
        """
        Get a summary of a faculty member's workload.
        """
        # Get base course assignments
        query = (
            select(
                Course,
                CourseProgramMapping.semester,
                Program.name.label('program_name'),
                FacultyCourseAssignment.is_primary
            )
            .select_from(FacultyCourseAssignment)
            .join(Course, FacultyCourseAssignment.course_id == Course.id)
            .join(CourseProgramMapping, Course.id == CourseProgramMapping.course_id)
            .join(Program, CourseProgramMapping.program_id == Program.id)
            .where(
                and_(
                    FacultyCourseAssignment.faculty_id == faculty_id,
                    FacultyCourseAssignment.is_active == True
                )
            )
        )
        
        # Apply filters
        if semester_id:
            query = query.where(CourseProgramMapping.semester_id == semester_id)
            
        if academic_year:
            query = query.where(Program.academic_year == academic_year)
        
        result = await db.execute(query)
        assignments = result.all()
        
        # Calculate workload metrics
        total_credits = sum(assignment.Course.credits for assignment in assignments)
        total_courses = len(assignments)
        primary_courses = sum(1 for a in assignments if a.is_primary)
        
        # Group by program and semester
        program_workload = {}
        for assignment in assignments:
            key = f"{assignment.program_name} - Semester {assignment.semester}"
            if key not in program_workload:
                program_workload[key] = {
                    'credits': 0,
                    'courses': 0,
                    'primary_courses': 0
                }
            program_workload[key]['credits'] += assignment.Course.credits
            program_workload[key]['courses'] += 1
            if assignment.is_primary:
                program_workload[key]['primary_courses'] += 1
        
        return FacultyWorkloadSummary(
            faculty_id=faculty_id,
            total_credits=total_credits,
            total_courses=total_courses,
            primary_courses=primary_courses,
            program_workload=program_workload,
            semester_id=semester_id,
            academic_year=academic_year
        )
    
    async def search_faculty(
        self,
        db: AsyncSession,
        *,
        query: str,
        department_id: Optional[str] = None,
        is_active: bool = True,
        skip: int = 0,
        limit: int = 100
    ) -> List[Faculty]:
        """
        Search for faculty members by name, email, or employee ID.
        """
        search = f"%{query}%"
        
        # Base query
        stmt = (
            select(Faculty)
            .where(
                and_(
                    or_(
                        Faculty.first_name.ilike(search),
                        Faculty.last_name.ilike(search),
                        Faculty.email.ilike(search),
                        Faculty.employee_id.ilike(search)
                    ),
                    Faculty.is_active == is_active
                )
            )
            .offset(skip)
            .limit(limit)
            .order_by(Faculty.last_name, Faculty.first_name)
        )
        
        # Apply department filter if provided
        if department_id:
            stmt = stmt.where(Faculty.department_id == department_id)
        
        result = await db.execute(stmt)
        return result.scalars().all()
    
    async def get_faculty_statistics(
        self,
        db: AsyncSession,
        *,
        department_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Get statistics about faculty members.
        """
        # Base query for faculty count
        query = select(
            func.count(Faculty.id).label('total'),
            func.sum(case((Faculty.is_active == True, 1), else_=0)).label('active'),
            func.sum(case((Faculty.is_active == False, 1), else_=0)).label('inactive')
        )
        
        # Apply department filter if provided
        if department_id:
            query = query.where(Faculty.department_id == department_id)
        
        # Execute count query
        counts = (await db.execute(query)).first()
        
        # Get faculty by designation
        designation_query = (
            select(
                Faculty.designation,
                func.count(Faculty.id).label('count')
            )
            .group_by(Faculty.designation)
        )
        
        if department_id:
            designation_query = designation_query.where(Faculty.department_id == department_id)
        
        designation_result = await db.execute(designation_query)
        by_designation = dict(designation_result.all())
        
        return {
            'total_faculty': counts.total or 0,
            'active_faculty': counts.active or 0,
            'inactive_faculty': counts.inactive or 0,
            'by_designation': by_designation,
            'department_id': department_id
        }


# Create a singleton instance
faculty = CRUDFaculty(Faculty)
