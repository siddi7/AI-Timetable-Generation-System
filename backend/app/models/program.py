from sqlalchemy import Column, String, Integer, Boolean, JSON, ForeignKey, Enum, Float
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID, ARRAY
import uuid

from app.db.base import Base

class Department(Base):
    """Represents an academic department within the institution."""
    
    __tablename__ = "departments"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code = Column(String(10), unique=True, nullable=False)  # e.g., "CS", "MATH"
    name = Column(String(100), nullable=False)  # e.g., "Computer Science"
    short_name = Column(String(20))  # e.g., "CSE"
    
    # Contact Information
    email = Column(String(100))
    phone = Column(String(20))
    office_location = Column(String(100))
    
    # Academic Information
    hod_id = Column(UUID(as_uuid=True), ForeignKey('faculty.id'))  # Head of Department
    
    # Status
    is_active = Column(Boolean, default=True)
    
    # Relationships
    programs = relationship("Program", back_populates="department")
    faculty = relationship("Faculty", back_populates="department")
    rooms = relationship("Room", back_populates="department")
    
    # Metadata
    metadata_ = Column("metadata", JSON)  # Additional metadata
    
    def __repr__(self):
        return f"<Department {self.code}: {self.name}>"
    
    def to_dict(self, include_related: bool = False):
        """Convert model to dictionary with optional related objects."""
        data = super().to_dict()
        
        # Remove the underscore from metadata field name
        if 'metadata_' in data:
            data['metadata'] = data.pop('metadata_')
            
        # Include related objects if requested
        if include_related and self.hod:
            data['hod'] = self.hod.to_dict()
            
        return data


class Program(Base):
    """Represents an academic program (e.g., B.Tech CSE, B.Sc. Physics)."""
    
    __tablename__ = "programs"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code = Column(String(20), unique=True, nullable=False)  # e.g., "BTECH-CS"
    name = Column(String(200), nullable=False)  # e.g., "Bachelor of Technology in Computer Science"
    short_name = Column(String(50))  # e.g., "B.Tech CSE"
    
    # NEP 2020 Specific Fields
    program_type = Column(Enum(
        'UNDERGRADUATE',
        'POSTGRADUATE',
        'INTEGRATED',
        'DIPLOMA',
        'PHD',
        'CERTIFICATE',
        name="program_type_enum"
    ), nullable=False)
    
    # Duration Information
    duration_years = Column(Integer, nullable=False)  # Standard duration in years
    total_credits = Column(Float)  # Total credits required for completion
    
    # Academic Structure
    department_id = Column(UUID(as_uuid=True), ForeignKey('departments.id'), nullable=False)
    
    # NEP 2020 Credit Distribution
    major_credits = Column(Float)  # Major credits (48 as per NEP)
    minor_credits = Column(Float)  # Minor credits (32 as per NEP)
    skill_enhancement_credits = Column(Float)  # SEC credits (20 as per NEP)
    ability_enhancement_credits = Column(Float)  # AEC/VAC credits (22 as per NEP)
    
    # Status
    is_active = Column(Boolean, default=True)
    
    # Relationships
    department = relationship("Department", back_populates="programs")
    students = relationship("Student", back_populates="program")
    courses = relationship("Course", back_populates="program")
    
    # Metadata
    metadata_ = Column("metadata", JSON)  # Additional metadata
    
    def __repr__(self):
        return f"<Program {self.code}: {self.name}>"
    
    def to_dict(self, include_related: bool = False):
        """Convert model to dictionary with optional related objects."""
        data = super().to_dict()
        
        # Remove the underscore from metadata field name
        if 'metadata_' in data:
            data['metadata'] = data.pop('metadata_')
            
        # Include related objects if requested
        if include_related:
            data['department'] = self.department.to_dict() if self.department else None
            
        return data


class ProgramStructure(Base):
    """Defines the structure of a program including semesters and courses."""
    
    __tablename__ = "program_structures"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    program_id = Column(UUID(as_uuid=True), ForeignKey('programs.id'), nullable=False)
    
    # Versioning
    version = Column(String(20), nullable=False)  # e.g., "2023-2024"
    is_current = Column(Boolean, default=True)  # Only one version should be current
    
    # Structure Definition
    semesters = Column(JSON)  # List of semesters with course requirements
    
    # NEP 2020 Specific
    exit_options = Column(JSON)  # Multiple exit points with certificates
    credit_transfer_rules = Column(JSON)  # Rules for credit transfer and mobility
    
    # Relationships
    program = relationship("Program")
    
    # Metadata
    description = Column(String(500))
    
    def __repr__(self):
        return f"<ProgramStructure {self.program.code} v{self.version}>"
    
    def get_semester_courses(self, semester: int) -> list:
        """Get list of courses for a specific semester."""
        if not self.semesters or semester < 1 or semester > len(self.semesters):
            return []
        return self.semesters[semester - 1].get('courses', [])
    
    def get_total_credits(self) -> float:
        """Calculate total credits required for the program."""
        if not self.semesters:
            return 0.0
            
        total = 0.0
        for semester in self.semesters:
            for course in semester.get('courses', []):
                total += course.get('credits', 0)
        return total
