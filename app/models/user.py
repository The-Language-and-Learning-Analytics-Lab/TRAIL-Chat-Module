from app.extensions import db
from sqlalchemy.orm import validates
from datetime import datetime

class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    clerk_id = db.Column(db.String(255), unique=True, nullable=True)
    username = db.Column(db.String(30), unique=True, nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False)
    image = db.Column(db.String(255), nullable=True)  # Storing image path or URL
    is_active = db.Column(db.Boolean, default=True)
    is_staff = db.Column(db.Boolean, default=False)
    date_joined = db.Column(db.DateTime, default=datetime.utcnow)

    user_type = db.Column(
        db.String(20),
        default="participant",
        nullable=False
    )

    password_hash = db.Column(db.String(128), nullable=True)  # Optional, depends on if Clerk handles all auth

    # Relationships
    researcher_request = db.relationship("ResearcherRequest", back_populates="user", uselist=False)

    def __repr__(self):
        return f"<User(username={self.username}, email={self.email})>"

    @validates('email')
    def validate_email(self, key, email):
        if '@' not in email:
            raise ValueError("Invalid email address")
        return email

class ResearcherRequest(db.Model):
    __tablename__ = "researcher_requests"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), unique=True, nullable=False)
    reason = db.Column(db.Text, nullable=False)
    institution = db.Column(db.String(255), nullable=False)
    status = db.Column(
        db.String(20),
        nullable=False,
        default="pending"
    )
    submitted_at = db.Column(db.DateTime, default=datetime.utcnow)
    processed_at = db.Column(db.DateTime, nullable=True)

    user = db.relationship("User", back_populates="researcher_request")

    def __repr__(self):
        return f"<ResearcherRequest(user={self.user.username}, status={self.status})>"
