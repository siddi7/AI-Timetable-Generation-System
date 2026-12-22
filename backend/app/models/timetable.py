from sqlalchemy import Column, String, Integer, ForeignKey, Enum, DateTime, Boolean, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID, ARRAY
import uuid
from datetime import datetime, time

from app.db.base import Base

class TimetableSlot(Base):
    """Represents a scheduled class session in the timetable."""
    
    __tablename__ = "timetable_slots"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # Basic Information
    name = Column(String(100))  # Optional name for the slot (e.g., "CS101 Lecture")
    description = Column(String(500))
    
    # Time Information
    day_of_week = Column(Enum(
        'MONDAY', 'TUESDAY', 'WEDNESDAY', 'THURSDAY', 'FRIDAY', 'SATURDAY', 'SUNDAY',
        name="day_of_week_enum"
    ), nullable=False)
    start_time = Column(DateTime, nullable=False)
    end_time = Column(DateTime, nullable=False)
    
    # Duration in minutes (derived from start and end times)
    duration_minutes = Column(Integer, nullable=False)
    
    # Recurrence
    is_recurring = Column(Boolean, default=True)
    recurrence_pattern = Column(JSON)  # For complex recurrence rules
    valid_from = Column(DateTime, nullable=False)
    valid_until = Column(DateTime)
    
    # Relationships
    course_id = Column(UUID(as_uuid=True), ForeignKey('courses.id'), nullable=False)
    faculty_id = Column(UUID(as_uuid=True), ForeignKey('faculty.id'))
    room_id = Column(UUID(as_uuid=True), ForeignKey('rooms.id'))
    section_id = Column(UUID(as_uuid=True), ForeignKey('sections.id'))
    
    # References
    course = relationship("Course", back_populates="timetable_slots")
    faculty = relationship("Faculty", back_populates="timetable_slots")
    room = relationship("Room", back_populates="timetable_slots")
    section = relationship("Section", back_populates="timetable_slots")
    
    # Status
    status = Column(Enum(
        'SCHEDULED',
        'CANCELLED',
        'COMPLETED',
        'RESCHEDULED',
        name="slot_status_enum"
    ), default='SCHEDULED')
    
    # Metadata
    academic_year = Column(String(9))  # Format: YYYY-YYYY
    semester = Column(Integer)
    
    # Attendance tracking
    attendance_taken = Column(Boolean, default=False)
    
    # Custom properties and methods
    @property
    def time_slot(self) -> str:
        """Returns a formatted time range string."""
        return f"{self.start_time.strftime('%H:%M')} - {self.end_time.strftime('%H:%M')}"
    
    @property
    def is_active(self) -> bool:
        """Check if this slot is currently active."""
        now = datetime.utcnow()
        return self.valid_from <= now and (self.valid_until is None or now <= self.valid_until)
    
    def to_dict(self, include_related: bool = False):
        """Convert model to dictionary with optional related objects."""
        data = super().to_dict()
        
        # Add computed fields
        data['time_slot'] = self.time_slot
        data['is_active'] = self.is_active
        
        # Include related objects if requested
        if include_related:
            data['course'] = self.course.to_dict() if self.course else None
            data['faculty'] = self.faculty.to_dict() if self.faculty else None
            data['room'] = self.room.to_dict() if self.room else None
            data['section'] = self.section.to_dict() if self.section else None
        
        return data
    
    def __repr__(self):
        return f"<TimetableSlot {self.course.code if self.course else 'No Course'} - {self.day_of_week} {self.time_slot}>"


class Section(Base):
    """Represents a class section (e.g., CS101-A, CS101-B) for a course in a specific semester."""
    
    __tablename__ = "sections"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(20), nullable=False)  # e.g., "A", "B", "1", "2"
    
    # Relationships
    course_id = Column(UUID(as_uuid=True), ForeignKey('courses.id'), nullable=False)
    faculty_id = Column(UUID(as_uuid=True), ForeignKey('faculty.id'))
    
    # Semester and Year
    academic_year = Column(String(9), nullable=False)  # Format: YYYY-YYYY
    semester = Column(Integer, nullable=False)
    
    # Capacity and Enrollment
    max_capacity = Column(Integer)
    current_enrollment = Column(Integer, default=0)
    
    # Status
    is_active = Column(Boolean, default=True)
    
    # Relationships
    course = relationship("Course")
    faculty = relationship("Faculty")
    timetable_slots = relationship("TimetableSlot", back_populates="section")
    
    def __repr__(self):
        return f"<Section {self.course.code if self.course else 'No Course'}-{self.name}>"
    
    @property
    def full_name(self) -> str:
        """Returns the full section name including course code."""
        return f"{self.course.code if self.course else 'No Course'}-{self.name}"
    
    def to_dict(self, include_related: bool = False):
        """Convert model to dictionary with optional related objects."""
        data = super().to_dict()
        
        # Add computed fields
        data['full_name'] = self.full_name
        
        # Include related objects if requested
        if include_related:
            data['course'] = self.course.to_dict() if self.course else None
            data['faculty'] = self.faculty.to_dict() if self.faculty else None
        
        return data
