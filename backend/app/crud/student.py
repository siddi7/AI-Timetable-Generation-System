from typing import Any, Dict, List, Optional, Union, Tuple
from datetime import datetime, date

from sqlalchemy import and_, or_, func, select, case, desc
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload, joinedload

from app.crud.base import CRUDBase
from app.models.student import Student, StudentEnrollment, StudentCourseHistory, StudentAttendance
from app.models.course import Course, CourseProgramMapping
from app.models.program import Program, Department
from app.schemas.student import (
    StudentCreate, 
    StudentUpdate, 
    StudentEnrollmentCreate,
    StudentCourseHistoryCreate,
    StudentAttendanceCreate,
    StudentAcademicSummary,
    StudentCourseProgress
)

class CRUDStudent(CRUDBase[Student, StudentCreate, StudentUpdate]):
    """
    CRUD operations for Student model with additional methods for student management.
    """
    
    async def get_by_roll_number(self, db: AsyncSession, *, roll_number: str) -> Optional[Student]:
        """
        Get a student by roll number (case-insensitive).
        """
        result = await db.execute(
            select(Student).where(func.lower(Student.roll_number) == func.lower(roll_number))
        )
        return result.scalars().first()
    
    async def get_by_email(self, db: AsyncSession, *, email: str) -> Optional[Student]:
        """
        Get a student by email (case-insensitive).
        """
        result = await db.execute(
            select(Student).where(func.lower(Student.email) == func.lower(email))
        )
        return result.scalars().first()
    
    async def get_with_details(
        self, 
        db: AsyncSession, 
        *, 
        id: str,
        include_enrollments: bool = True,
        include_course_history: bool = False,
        include_attendance: bool = False
    ) -> Optional[Student]:
        """
        Get a student with related data (enrollments, course history, attendance).
        """
        query = select(Student).where(Student.id == id)
        
        # Eager load related data based on parameters
        if include_enrollments:
            query = query.options(
                selectinload(Student.enrollments)
                .joinedload(StudentEnrollment.program)
            )
        
        if include_course_history:
            query = query.options(
                selectinload(Student.course_history)
                .joinedload(StudentCourseHistory.course)
            )
            
        if include_attendance:
            query = query.options(
                selectinload(Student.attendance_records)
                .joinedload(StudentAttendance.course)
            )
        
        result = await db.execute(query)
        return result.scalars().first()
    
    async def get_multi_by_program(
        self, 
        db: AsyncSession, 
        *, 
        program_id: str,
        academic_year: Optional[str] = None,
        is_active: bool = True,
        skip: int = 0, 
        limit: int = 100
    ) -> List[Student]:
        """
        Get all students enrolled in a specific program.
        """
        query = (
            select(Student)
            .join(StudentEnrollment, Student.id == StudentEnrollment.student_id)
            .where(StudentEnrollment.program_id == program_id)
            .offset(skip)
            .limit(limit)
            .order_by(Student.roll_number)
        )
        
        if academic_year:
            query = query.where(StudentEnrollment.academic_year == academic_year)
            
        if is_active is not None:
            query = query.where(StudentEnrollment.is_active == is_active)
            
        result = await db.execute(query)
        return result.scalars().all()
    
    async def enroll_in_program(
        self,
        db: AsyncSession,
        *,
        student_id: str,
        program_id: str,
        enrollment_date: date,
        academic_year: str,
        semester: int = 1,
        is_active: bool = True
    ) -> StudentEnrollment:
        """
        Enroll a student in a program.
        """
        # Check if student is already enrolled in this program
        existing = await db.execute(
            select(StudentEnrollment).where(
                and_(
                    StudentEnrollment.student_id == student_id,
                    StudentEnrollment.program_id == program_id,
                    StudentEnrollment.academic_year == academic_year
                )
            )
        )
        
        if existing.scalars().first():
            raise ValueError("Student is already enrolled in this program for the specified academic year")
        
        # Create new enrollment
        enrollment = StudentEnrollment(
            student_id=student_id,
            program_id=program_id,
            enrollment_date=enrollment_date,
            academic_year=academic_year,
            current_semester=semester,
            is_active=is_active
        )
        
        db.add(enrollment)
        await db.commit()
        await db.refresh(enrollment)
        return enrollment
    
    async def update_enrollment_status(
        self,
        db: AsyncSession,
        *,
        enrollment_id: str,
        is_active: bool,
        end_date: Optional[date] = None
    ) -> Optional[StudentEnrollment]:
        """
        Update a student's enrollment status.
        """
        result = await db.execute(
            select(StudentEnrollment).where(StudentEnrollment.id == enrollment_id)
        )
        enrollment = result.scalars().first()
        
        if not enrollment:
            return None
            
        enrollment.is_active = is_active
        if not is_active and end_date:
            enrollment.end_date = end_date
            
        db.add(enrollment)
        await db.commit()
        await db.refresh(enrollment)
        return enrollment
    
    async def add_course_to_history(
        self,
        db: AsyncSession,
        *,
        student_id: str,
        course_id: str,
        semester_id: str,
        grade: Optional[str] = None,
        credits_earned: Optional[float] = None,
        is_completed: bool = False
    ) -> StudentCourseHistory:
        """
        Add a course to a student's academic history.
        """
        # Check if course already exists in history
        existing = await db.execute(
            select(StudentCourseHistory).where(
                and_(
                    StudentCourseHistory.student_id == student_id,
                    StudentCourseHistory.course_id == course_id,
                    StudentCourseHistory.semester_id == semester_id
                )
            )
        )
        
        if existing.scalars().first():
            raise ValueError("This course already exists in the student's academic history for this semester")
        
        # Get course details if credits not provided
        if credits_earned is None:
            course = await db.execute(
                select(Course).where(Course.id == course_id)
            )
            course = course.scalars().first()
            if not course:
                raise ValueError("Course not found")
            credits_earned = course.credits
        
        # Create course history entry
        history = StudentCourseHistory(
            student_id=student_id,
            course_id=course_id,
            semester_id=semester_id,
            grade=grade,
            credits_earned=credits_earned,
            is_completed=is_completed,
            completion_date=datetime.utcnow() if is_completed else None
        )
        
        db.add(history)
        await db.commit()
        await db.refresh(history)
        return history
    
    async def record_attendance(
        self,
        db: AsyncSession,
        *,
        student_id: str,
        course_id: str,
        date: date,
        status: str,
        recorded_by: str,
        notes: Optional[str] = None
    ) -> StudentAttendance:
        """
        Record attendance for a student in a course.
        """
        # Check if attendance already recorded for this date
        existing = await db.execute(
            select(StudentAttendance).where(
                and_(
                    StudentAttendance.student_id == student_id,
                    StudentAttendance.course_id == course_id,
                    StudentAttendance.date == date
                )
            )
        )
        
        if existing.scalars().first():
            raise ValueError("Attendance already recorded for this student on the specified date")
        
        # Create attendance record
        attendance = StudentAttendance(
            student_id=student_id,
            course_id=course_id,
            date=date,
            status=status,
            recorded_by=recorded_by,
            notes=notes,
            recorded_at=datetime.utcnow()
        )
        
        db.add(attendance)
        await db.commit()
        await db.refresh(attendance)
        return attendance
    
    async def get_academic_summary(
        self,
        db: AsyncSession,
        *,
        student_id: str,
        program_id: Optional[str] = None
    ) -> StudentAcademicSummary:
        """
        Get an academic summary for a student.
        """
        # Get current enrollment if program_id not provided
        if not program_id:
            enrollment = await db.execute(
                select(StudentEnrollment)
                .where(
                    and_(
                        StudentEnrollment.student_id == student_id,
                        StudentEnrollment.is_active == True
                    )
                )
                .order_by(desc(StudentEnrollment.enrollment_date))
                .limit(1)
            )
            enrollment = enrollment.scalars().first()
            
            if not enrollment:
                raise ValueError("Student is not currently enrolled in any program")
                
            program_id = enrollment.program_id
        
        # Get program details
        program = await db.execute(
            select(Program)
            .join(Department, Program.department_id == Department.id)
            .where(Program.id == program_id)
        )
        program = program.scalars().first()
        
        if not program:
            raise ValueError("Program not found")
        
        # Get all courses in the program
        program_courses = await db.execute(
            select(
                CourseProgramMapping,
                Course
            )
            .join(Course, CourseProgramMapping.course_id == Course.id)
            .where(CourseProgramMapping.program_id == program_id)
            .order_by(
                CourseProgramMapping.semester,
                Course.code
            )
        )
        
        # Get student's course history
        history = await db.execute(
            select(StudentCourseHistory)
            .join(Course, StudentCourseHistory.course_id == Course.id)
            .where(
                and_(
                    StudentCourseHistory.student_id == student_id,
                    StudentCourseHistory.program_id == program_id
                )
            )
            .order_by(StudentCourseHistory.completion_date.desc())
        )
        history = history.scalars().all()
        
        # Calculate statistics
        total_credits_required = sum(pc.Course.credits for pc in program_courses)
        completed_courses = [h for h in history if h.is_completed]
        total_credits_earned = sum(h.credits_earned or 0 for h in completed_courses)
        
        # Group by semester
        semesters = {}
        for h in history:
            if h.semester_id not in semesters:
                semesters[h.semester_id] = []
            semesters[h.semester_id].append(h)
        
        # Calculate CGPA (assuming 4.0 scale)
        grade_points = {
            'A+': 4.0, 'A': 4.0, 'A-': 3.7,
            'B+': 3.3, 'B': 3.0, 'B-': 2.7,
            'C+': 2.3, 'C': 2.0, 'C-': 1.7,
            'D+': 1.3, 'D': 1.0, 'F': 0.0
        }
        
        total_quality_points = 0
        graded_courses = 0
        
        for h in completed_courses:
            if h.grade and h.grade.upper() in grade_points:
                total_quality_points += (grade_points[h.grade.upper()] * (h.credits_earned or 0))
                graded_courses += 1
        
        cgpa = round(total_quality_points / total_credits_earned, 2) if total_credits_earned > 0 else 0.0
        
        # Calculate attendance percentage
        attendance = await db.execute(
            select(
                func.count(StudentAttendance.id).label('total'),
                func.sum(case((StudentAttendance.status == 'present', 1), else_=0)).label('present')
            )
            .where(StudentAttendance.student_id == student_id)
        )
        attendance = attendance.first()
        
        attendance_percentage = (
            (attendance.present / attendance.total * 100) 
            if attendance and attendance.total > 0 
            else 0.0
        )
        
        return StudentAcademicSummary(
            student_id=student_id,
            program_id=program_id,
            program_name=program.name,
            department_name=program.department.name if program.department else None,
            total_credits_required=total_credits_required,
            total_credits_earned=total_credits_earned,
            cgpa=cgpa,
            attendance_percentage=round(attendance_percentage, 2),
            courses_completed=len(completed_courses),
            courses_in_progress=len([h for h in history if not h.is_completed]),
            semesters_completed=len(semesters),
            last_updated=datetime.utcnow()
        )
    
    async def get_course_progress(
        self,
        db: AsyncSession,
        *,
        student_id: str,
        course_id: str
    ) -> StudentCourseProgress:
        """
        Get a student's progress in a specific course.
        """
        # Get course details
        course = await db.execute(
            select(Course).where(Course.id == course_id)
        )
        course = course.scalars().first()
        
        if not course:
            raise ValueError("Course not found")
        
        # Get course history
        history = await db.execute(
            select(StudentCourseHistory)
            .where(
                and_(
                    StudentCourseHistory.student_id == student_id,
                    StudentCourseHistory.course_id == course_id
                )
            )
            .order_by(desc(StudentCourseHistory.completion_date))
            .limit(1)
        )
        history = history.scalars().first()
        
        # Get attendance records
        attendance = await db.execute(
            select(StudentAttendance)
            .where(
                and_(
                    StudentAttendance.student_id == student_id,
                    StudentAttendance.course_id == course_id
                )
            )
            .order_by(StudentAttendance.date)
        )
        attendance_records = attendance.scalars().all()
        
        # Calculate attendance percentage
        total_classes = len(attendance_records)
        present_classes = sum(1 for a in attendance_records if a.status.lower() == 'present')
        attendance_percentage = (present_classes / total_classes * 100) if total_classes > 0 else 0.0
        
        # Get grades if available
        current_grade = history.grade if history else None
        is_completed = history.is_completed if history else False
        completion_date = history.completion_date if history else None
        
        return StudentCourseProgress(
            student_id=student_id,
            course_id=course_id,
            course_code=course.code,
            course_name=course.name,
            credits=course.credits,
            is_completed=is_completed,
            completion_date=completion_date,
            current_grade=current_grade,
            attendance_percentage=round(attendance_percentage, 2),
            total_classes=total_classes,
            classes_attended=present_classes,
            last_updated=datetime.utcnow()
        )
    
    async def search_students(
        self,
        db: AsyncSession,
        *,
        query: str,
        program_id: Optional[str] = None,
        semester: Optional[int] = None,
        is_active: bool = True,
        skip: int = 0,
        limit: int = 100
    ) -> List[Student]:
        """
        Search for students by name, email, or roll number.
        """
        search = f"%{query}%"
        
        # Base query
        stmt = (
            select(Student)
            .where(
                and_(
                    or_(
                        Student.first_name.ilike(search),
                        Student.last_name.ilike(search),
                        Student.email.ilike(search),
                        Student.roll_number.ilike(search)
                    ),
                    Student.is_active == is_active
                )
            )
            .offset(skip)
            .limit(limit)
            .order_by(Student.roll_number)
        )
        
        # Apply program filter if provided
        if program_id:
            stmt = stmt.join(
                StudentEnrollment,
                and_(
                    Student.id == StudentEnrollment.student_id,
                    StudentEnrollment.program_id == program_id,
                    StudentEnrollment.is_active == is_active
                )
            )
            
            # Apply semester filter if provided
            if semester is not None:
                stmt = stmt.where(StudentEnrollment.current_semester == semester)
        
        result = await db.execute(stmt)
        return result.scalars().all()
    
    async def get_student_statistics(
        self,
        db: AsyncSession,
        *,
        program_id: Optional[str] = None,
        department_id: Optional[str] = None,
        academic_year: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Get statistics about students.
        """
        # Base query for student count
        query = select(
            func.count(Student.id).label('total'),
            func.sum(case((Student.gender == 'M', 1), else_=0)).label('male'),
            func.sum(case((Student.gender == 'F', 1), else_=0)).label('female'),
            func.sum(case((Student.gender.notin_(['M', 'F']), 1), else_=0)).label('other')
        )
        
        # Apply filters
        if program_id or department_id or academic_year:
            query = query.join(
                StudentEnrollment,
                Student.id == StudentEnrollment.student_id
            )
            
            if program_id:
                query = query.where(StudentEnrollment.program_id == program_id)
                
            if department_id:
                query = query.join(
                    Program,
                    StudentEnrollment.program_id == Program.id
                ).where(Program.department_id == department_id)
                
            if academic_year:
                query = query.where(StudentEnrollment.academic_year == academic_year)
        
        # Execute count query
        counts = (await db.execute(query)).first()
        
        # Get students by program
        program_query = (
            select(
                Program.name.label('program_name'),
                func.count(Student.id).label('count')
            )
            .select_from(Student)
            .join(StudentEnrollment, Student.id == StudentEnrollment.student_id)
            .join(Program, StudentEnrollment.program_id == Program.id)
            .where(StudentEnrollment.is_active == True)
            .group_by(Program.name)
        )
        
        if department_id:
            program_query = program_query.where(Program.department_id == department_id)
            
        if academic_year:
            program_query = program_query.where(StudentEnrollment.academic_year == academic_year)
        
        program_result = await db.execute(program_query)
        by_program = dict(program_result.all())
        
        return {
            'total_students': counts.total or 0,
            'male_students': counts.male or 0,
            'female_students': counts.female or 0,
            'other_gender': counts.other or 0,
            'by_program': by_program,
            'program_id': program_id,
            'department_id': department_id,
            'academic_year': academic_year
        }


# Create a singleton instance
student = CRUDStudent(Student)
