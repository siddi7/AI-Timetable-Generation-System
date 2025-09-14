from sqlalchemy import Column, String, Integer, Boolean, JSON, ForeignKey, Enum
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID
import uuid

from app.db.base import Base

class Faculty(Base):
    """Faculty model representing teaching staff in the institution."""
    
    __tablename__ = "faculty"
    
    id = Column(UUID(as_uuid=True), primary_key=True, index=True, default=uuid.uuid4)
    employee_id = Column(String(20), unique=True, index=True, nullable=False)
    first_name = Column(String(100), nullable=False)
    last_name = Column(String(100), nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    phone = Column(String(20))
    
    # Professional Information
    designation = Column(Enum(
        'PROFESSOR',
        'ASSOCIATE_PROFESSOR',
        'ASSISTANT_PROFESSOR',
        'LECTURER',
        'VISITING_FACULTY',
        name="faculty_designation_enum"
    ))
    
    department_id = Column(UUID(as_uuid=True), ForeignKey('departments.id'), nullable=False)
    qualification = Column(JSON)  # List of degrees with details
    specialization = Column(JSON)  # Areas of expertise
    
    # Workload Configuration
    max_weekly_hours = Column(Integer, default=40)  # Maximum teaching hours per week
    preferred_work_hours = Column(JSON)  # Preferred working hours and days
    
    # Availability
    is_available = Column(Boolean, default=True)
    availability_schedule = Column(JSON)  # Weekly availability matrix
    
    # Authentication & Permissions
    hashed_password = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True)
    is_superuser = Column(Boolean, default=False)
    
    # Relationships
    department = relationship("Department", back_populates="faculty")
    course_assignments = relationship("FacultyCourseAssignment", back_populates="faculty")
    timetable_slots = relationship("TimetableSlot", back_populates="faculty")
    
    # Metadata
    preferences = Column(JSON)  # Teaching preferences, room preferences, etc.
    
    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"
    
    def __repr__(self):
        return f"<Faculty {self.employee_id}: {self.full_name}>"
    
    def to_dict(self, include_sensitive: bool = False):
        """Convert model to dictionary with sensitive data protection."""
        data = super().to_dict()
        
        # Remove sensitive data by default
        if not include_sensitive:
            data.pop('hashed_password', None)
            data.pop('is_superuser', None)
        
        # Add computed fields
        data['full_name'] = self.full_name
        
        return data


class FacultyCourseAssignment(Base):
    """Junction table for many-to-many relationship between Faculty and Course."""
    
    __tablename__ = "faculty_course_assignments"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    faculty_id = Column(UUID(as_uuid=True), ForeignKey('faculty.id'), nullable=False)
    course_id = Column(UUID(as_uuid=True), ForeignKey('courses.id'), nullable=False)
    
    # Assignment details
    semester = Column(Integer, nullable=False)
    academic_year = Column(String(9), nullable=False)  # Format: YYYY-YYYY
    is_primary = Column(Boolean, default=True)  # Primary or secondary instructor
    
    # Relationships
    faculty = relationship("Faculty", back_populates="course_assignments")
    course = relationship("Course", back_populates="faculty_assignments")
    
    # Metadata
    teaching_load = Column(Integer)  # Credits or hours assigned for this course
    
    def __repr__(self):
        return f"<FacultyCourseAssignment {self.faculty_id} -> {self.course_id}>"
    
    def to_dict(self, include_related: bool = False):
        """Convert model to dictionary with optional related objects."""
        data = super().to_dict()
        
        if include_related:
            data['faculty'] = self.faculty.to_dict()
            data['course'] = self.course.to_dict()
        
        return data
