from sqlalchemy import Column, String, Integer, Float, Enum, ForeignKey, JSON, Boolean
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID
import uuid

from app.db.base import Base

class Course(Base):
    """Course model representing academic courses in the NEP 2020 framework."""
    
    __tablename__ = "courses"
    
    id = Column(UUID(as_uuid=True), primary_key=True, index=True, default=uuid.uuid4)
    code = Column(String(20), unique=True, index=True, nullable=False)
    name = Column(String(200), nullable=False)
    description = Column(String(1000))
    
    # NEP 2020 Specific Fields
    course_type = Column(Enum(
        'MAJOR', 
        'MINOR', 
        'SEC',  # Skill Enhancement Course
        'AEC',  # Ability Enhancement Compulsory
        'VAC',  # Value Added Course
        'PRACTICAL',
        'INTERNSHIP',
        'RESEARCH',
        name="course_type_enum"
    ), nullable=False)
    
    credits = Column(Float, nullable=False)  # As per NEP 2020 credit system
    theory_hours = Column(Integer, default=0)  # Per week
    practical_hours = Column(Integer, default=0)  # Per week
    tutorial_hours = Column(Integer, default=0)  # Per week
    
    # Prerequisites and dependencies
    prerequisites = Column(JSON, default=list)  # List of course codes
    corequisites = Column(JSON, default=list)  # List of course codes
    
    # Program and semester info
    program_id = Column(UUID(as_uuid=True), ForeignKey('programs.id'), nullable=False)
    min_semester = Column(Integer, nullable=False)  # Minimum semester when this course can be taken
    max_semester = Column(Integer)  # Maximum semester when this course can be taken
    
    # Relationships
    program = relationship("Program", back_populates="courses")
    timetable_slots = relationship("TimetableSlot", back_populates="course")
    faculty_assignments = relationship("FacultyCourseAssignment", back_populates="course")
    
    # Capacity and constraints
    max_students = Column(Integer)  # Maximum number of students that can enroll
    is_active = Column(Boolean, default=True)
    
    # Metadata
    learning_outcomes = Column(JSON, default=list)  # List of learning outcomes
    evaluation_pattern = Column(JSON)  # Evaluation criteria and weightage
    
    def __repr__(self):
        return f"<Course {self.code}: {self.name}>"
    
    def to_dict(self):
        """Convert model to dictionary with additional computed fields."""
        data = super().to_dict()
        data['total_hours_per_week'] = self.theory_hours + self.practical_hours + self.tutorial_hours
        return data
