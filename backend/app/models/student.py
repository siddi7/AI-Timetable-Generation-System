from sqlalchemy import Column, String, Integer, Boolean, JSON, ForeignKey, Enum, Date, Float
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID
import uuid
from datetime import date

from app.db.base import Base

class Student(Base):
    """Student model representing enrolled students in the institution."""
    
    __tablename__ = "students"
    
    id = Column(UUID(as_uuid=True), primary_key=True, index=True, default=uuid.uuid4)
    enrollment_number = Column(String(20), unique=True, index=True, nullable=False)
    first_name = Column(String(100), nullable=False)
    last_name = Column(String(100), nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    phone = Column(String(20))
    date_of_birth = Column(Date)
    gender = Column(Enum('MALE', 'FEMALE', 'OTHER', name="gender_enum"))
    
    # Academic Information
    program_id = Column(UUID(as_uuid=True), ForeignKey('programs.id'), nullable=False)
    current_semester = Column(Integer, nullable=False, default=1)
    enrollment_date = Column(Date, default=date.today)
    expected_graduation_date = Column(Date)
    
    # NEP 2020 Specific Fields
    entry_qualification = Column(JSON)  # Previous qualifications
    credit_earned = Column(Float, default=0.0)  # Total credits earned
    cgpa = Column(Float)  # Cumulative Grade Point Average
    
    # Authentication & Status
    hashed_password = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True)
    
    # Relationships
    program = relationship("Program", back_populates="students")
    course_registrations = relationship("CourseRegistration", back_populates="student")
    
    # Preferences
    preferences = Column(JSON)  # Course preferences, time preferences, etc.
    
    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"
    
    @property
    def current_semester_name(self) -> str:
        """Returns the current semester name (e.g., '1st Semester')."""
        if self.current_semester == 1:
            return "1st Semester"
        elif self.current_semester == 2:
            return "2nd Semester"
        elif self.current_semester == 3:
            return "3rd Semester"
        else:
            return f"{self.current_semester}th Semester"
    
    def __repr__(self):
        return f"<Student {self.enrollment_number}: {self.full_name}>"
    
    def to_dict(self, include_sensitive: bool = False):
        """Convert model to dictionary with sensitive data protection."""
        data = super().to_dict()
        
        # Remove sensitive data by default
        if not include_sensitive:
            data.pop('hashed_password', None)
        
        # Add computed fields
        data['full_name'] = self.full_name
        data['current_semester_name'] = self.current_semester_name
        
        return data


class CourseRegistration(Base):
    """Junction table for many-to-many relationship between Student and Course."""
    
    __tablename__ = "course_registrations"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    student_id = Column(UUID(as_uuid=True), ForeignKey('students.id'), nullable=False)
    course_id = Column(UUID(as_uuid=True), ForeignKey('courses.id'), nullable=False)
    
    # Registration details
    academic_year = Column(String(9), nullable=False)  # Format: YYYY-YYYY
    semester = Column(Integer, nullable=False)
    registration_date = Column(Date, default=date.today)
    
    # Grading
    grade = Column(String(2))  # A, A-, B+, etc.
    grade_points = Column(Float)  # 10, 9, 8, etc.
    credits_earned = Column(Float)
    
    # Status
    status = Column(Enum(
        'REGISTERED',
        'COMPLETED',
        'DROPPED',
        'FAILED',
        'AUDIT',
        name="course_status_enum"
    ), default='REGISTERED')
    
    # Relationships
    student = relationship("Student", back_populates="course_registrations")
    course = relationship("Course")
    
    def __repr__(self):
        return f"<CourseRegistration {self.student_id} -> {self.course_id}>"
    
    def to_dict(self, include_related: bool = False):
        """Convert model to dictionary with optional related objects."""
        data = super().to_dict()
        
        if include_related:
            data['student'] = self.student.to_dict()
            data['course'] = self.course.to_dict()
        
        return data
