from sqlalchemy import Column, String, Boolean, ForeignKey, DateTime, Enum, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID, ARRAY
from sqlalchemy.sql import func
import uuid

from app.db.base import Base

class User(Base):
    """Base user model for authentication and authorization."""
    
    __tablename__ = "users"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String(255), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    
    # User Information
    first_name = Column(String(100))
    last_name = Column(String(100))
    phone = Column(String(20))
    
    # Authentication
    is_active = Column(Boolean, default=True)
    is_verified = Column(Boolean, default=False)
    is_superuser = Column(Boolean, default=False)
    
    # Timestamps
    last_login = Column(DateTime)
    date_joined = Column(DateTime, server_default=func.now())
    
    # Relationships
    roles = relationship("UserRole", back_populates="user")
    
    @property
    def full_name(self) -> str:
        """Return the full name of the user."""
        return f"{self.first_name or ''} {self.last_name or ''}".strip()
    
    def __repr__(self):
        return f"<User {self.email}>"
    
    def to_dict(self, include_sensitive: bool = False):
        """Convert model to dictionary with sensitive data protection."""
        data = super().to_dict()
        
        # Remove sensitive data by default
        if not include_sensitive:
            data.pop('hashed_password', None)
            
        # Add computed fields
        data['full_name'] = self.full_name
        
        return data


class Role(Base):
    """Role model for role-based access control."""
    
    __tablename__ = "roles"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(50), unique=True, nullable=False)  # e.g., 'admin', 'faculty', 'student'
    description = Column(String(255))
    
    # Permissions
    permissions = Column(ARRAY(String))  # List of permission strings
    
    # Status
    is_active = Column(Boolean, default=True)
    
    # Relationships
    users = relationship("UserRole", back_populates="role")
    
    def __repr__(self):
        return f"<Role {self.name}>"
    
    def has_permission(self, permission: str) -> bool:
        """Check if the role has a specific permission."""
        if not self.permissions:
            return False
        return permission in self.permissions


class UserRole(Base):
    """Junction table for many-to-many relationship between User and Role."""
    
    __tablename__ = "user_roles"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey('users.id'), nullable=False)
    role_id = Column(UUID(as_uuid=True), ForeignKey('roles.id'), nullable=False)
    
    # Context-specific data (e.g., department for faculty, program for students)
    context_id = Column(UUID(as_uuid=True))  # Could be department_id, program_id, etc.
    context_type = Column(String(50))  # e.g., 'department', 'program'
    
    # Status
    is_active = Column(Boolean, default=True)
    
    # Relationships
    user = relationship("User", back_populates="roles")
    role = relationship("Role", back_populates="users")
    
    def __repr__(self):
        return f"<UserRole {self.user_id} -> {self.role_id}>"


class RefreshToken(Base):
    """Refresh token for JWT authentication."""
    
    __tablename__ = "refresh_tokens"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey('users.id'), nullable=False)
    token = Column(String(500), unique=True, nullable=False)
    
    # Device Information
    user_agent = Column(String(500))
    ip_address = Column(String(45))  # IPv6 can be up to 45 chars
    
    # Expiration
    expires_at = Column(DateTime, nullable=False)
    revoked_at = Column(DateTime)
    
    # Metadata
    created_at = Column(DateTime, server_default=func.now())
    
    # Relationships
    user = relationship("User")
    
    @property
    def is_active(self) -> bool:
        """Check if the refresh token is still active."""
        from datetime import datetime
        now = datetime.utcnow()
        return not self.revoked_at and now < self.expires_at
    
    def revoke(self):
        """Revoke the refresh token."""
        from datetime import datetime
        self.revoked_at = datetime.utcnow()
    
    def __repr__(self):
        return f"<RefreshToken {self.id} for user {self.user_id}>"


class AuditLog(Base):
    """Audit log for tracking important system events."""
    
    __tablename__ = "audit_logs"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # Action Information
    action = Column(String(100), nullable=False)  # e.g., 'user.login', 'timetable.update'
    resource_type = Column(String(50))  # e.g., 'user', 'timetable', 'course'
    resource_id = Column(String(36))  # ID of the affected resource
    
    # User Information
    user_id = Column(UUID(as_uuid=True), ForeignKey('users.id'))
    user_ip = Column(String(45))  # IPv6 can be up to 45 chars
    user_agent = Column(String(500))
    
    # Request Information
    request_id = Column(String(36))  # For correlating with request logs
    status = Column(Enum(
        'SUCCESS',
        'FAILURE',
        'PENDING',
        name="audit_log_status_enum"
    ), nullable=False)
    
    # Additional Data
    metadata_ = Column("metadata", JSON)  # Additional context data
    
    # Timestamp
    created_at = Column(DateTime, server_default=func.now())
    
    # Relationships
    user = relationship("User")
    
    def to_dict(self):
        """Convert model to dictionary."""
        data = super().to_dict()
        
        # Remove the underscore from metadata field name
        if 'metadata_' in data:
            data['metadata'] = data.pop('metadata_')
            
        return data
    
    def __repr__(self):
        return f"<AuditLog {self.action} by {self.user_id} at {self.created_at}>"
