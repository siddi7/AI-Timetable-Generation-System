from datetime import datetime

from sqlalchemy import DateTime, func, Column, String, Integer, Boolean, JSON, ForeignKey, Enum
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID, ARRAY
import uuid

from app.db.base import Base

class Room(Base):
    """Represents a physical room or space that can be booked for academic purposes."""
    
    __tablename__ = "rooms"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code = Column(String(20), unique=True, nullable=False)  # e.g., "A101", "LAB-3"
    name = Column(String(100))  # Optional descriptive name
    
    # Location Information
    building = Column(String(100), nullable=False)
    floor = Column(String(10))
    
    # Capacity and Type
    capacity = Column(Integer, nullable=False)  # Maximum number of occupants
    room_type = Column(Enum(
        'LECTURE_HALL',
        'CLASSROOM',
        'LABORATORY',
        'SEMINAR_ROOM',
        'AUDITORIUM',
        'COMMON_ROOM',
        name="room_type_enum"
    ), nullable=False)
    
    # Equipment and Facilities
    equipment = Column(JSON)  # List of equipment available in the room
    facilities = Column(ARRAY(String))  # List of facilities (e.g., ['PROJECTOR', 'WHITEBOARD', 'AC'])
    
    # Availability
    is_active = Column(Boolean, default=True)
    available_from = Column(DateTime)  # When the room becomes available
    available_until = Column(DateTime)  # When the room becomes unavailable
    
    # Department/Group Ownership
    department_id = Column(UUID(as_uuid=True), ForeignKey('departments.id'))
    
    # Relationships
    department = relationship("Department", back_populates="rooms")
    timetable_slots = relationship("TimetableSlot", back_populates="room")
    
    # Constraints and Preferences
    constraints = Column(JSON)  # Room-specific constraints
    
    @property
    def full_name(self) -> str:
        """Returns a full descriptive name for the room."""
        return f"{self.building} {self.code} - {self.name or 'Room'}"
    
    @property
    def is_available(self) -> bool:
        """Check if the room is currently available."""
        if not self.is_active:
            return False
            
        now = datetime.utcnow()
        if self.available_from and now < self.available_from:
            return False
        if self.available_until and now > self.available_until:
            return False
            
        return True
    
    def get_availability(self, start_time: datetime, end_time: datetime) -> bool:
        """Check if the room is available during the specified time range."""
        if not self.is_active:
            return False
            
        if self.available_from and end_time < self.available_from:
            return False
        if self.available_until and start_time > self.available_until:
            return False
            
        # TODO: Check against existing bookings in this time range
        # This would involve querying the TimetableSlot model
        
        return True
    
    def to_dict(self, include_related: bool = False):
        """Convert model to dictionary with optional related objects."""
        data = super().to_dict()
        
        # Add computed fields
        data['full_name'] = self.full_name
        data['is_available'] = self.is_available
        
        # Include related objects if requested
        if include_related and self.department:
            data['department'] = self.department.to_dict()
        
        return data
    
    def __repr__(self):
        return f"<Room {self.code} ({self.room_type}, Capacity: {self.capacity})>"


class RoomBooking(Base):
    """Tracks ad-hoc room bookings outside of the regular timetable."""
    
    __tablename__ = "room_bookings"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # Booking Details
    title = Column(String(200), nullable=False)
    description = Column(String(500))
    
    # Time Information
    start_time = Column(DateTime, nullable=False)
    end_time = Column(DateTime, nullable=False)
    
    # Relationships
    room_id = Column(UUID(as_uuid=True), ForeignKey('rooms.id'), nullable=False)
    booked_by_id = Column(UUID(as_uuid=True), ForeignKey('faculty.id'), nullable=False)
    
    # Status
    status = Column(Enum(
        'PENDING',
        'APPROVED',
        'REJECTED',
        'CANCELLED',
        'COMPLETED',
        name="booking_status_enum"
    ), default='PENDING')
    
    # Metadata
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    
    # Relationships
    room = relationship("Room")
    booked_by = relationship("Faculty")
    
    @property
    def duration_minutes(self) -> int:
        """Calculate duration of the booking in minutes."""
        return int((self.end_time - self.start_time).total_seconds() / 60)
    
    def to_dict(self, include_related: bool = False):
        """Convert model to dictionary with optional related objects."""
        data = super().to_dict()
        
        # Add computed fields
        data['duration_minutes'] = self.duration_minutes
        
        # Include related objects if requested
        if include_related:
            data['room'] = self.room.to_dict() if self.room else None
            data['booked_by'] = self.booked_by.to_dict() if self.booked_by else None
        
        return data
    
    def __repr__(self):
        return f"<RoomBooking {self.title} - {self.start_time.strftime('%Y-%m-%d %H:%M')} to {self.end_time.strftime('%H:%M')}>"
