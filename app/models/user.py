from app.extensions import db
from sqlalchemy.orm import validates
from datetime import datetime

class User(db.Model):
    __tablename__ = "accounts_customuser"

    id = db.Column(db.Integer, primary_key=True)
    # You had a typo here — it should be db.Column, not db.session.Column
    password = db.Column(db.String(128), nullable=True)
    last_login = db.Column(db.DateTime, nullable=True)
    is_superuser = db.Column(db.Boolean, default=False)
    clerk_id = db.Column(db.String(255), unique=True, nullable=True)
    username = db.Column(db.String(30), unique=True, nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False)
    image = db.Column(db.String(255), nullable=True)
    is_active = db.Column(db.Boolean, default=True)
    is_staff = db.Column(db.Boolean, default=False)
    date_joined = db.Column(db.DateTime, default=datetime.utcnow)
    user_type = db.Column(db.String(20), default="participant", nullable=False)

    # relationship back-ref from ResearcherRequest
    researcher_request = db.relationship("ResearcherRequest", back_populates="user", uselist=False)

    def __repr__(self):
        return f"<User(username={self.username!r}, email={self.email!r})>"

    @validates('email')
    def validate_email(self, key, address):
        if '@' not in address:
            raise ValueError("Invalid email address")
        return address

class ResearcherRequest(db.Model):
    __tablename__ = "accounts_researcherrequest"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("accounts_customuser.id"),  # ← point at the correct table
        unique=True,
        nullable=False
    )
    reason = db.Column(db.Text, nullable=False)
    institution = db.Column(db.String(255), nullable=False)
    status = db.Column(db.String(20), default="pending", nullable=False)
    submitted_at = db.Column(db.DateTime, default=datetime.utcnow)
    processed_at = db.Column(db.DateTime, nullable=True)

    user = db.relationship("User", back_populates="researcher_request")

    def __repr__(self):
        return f"<ResearcherRequest(user={self.user.username!r}, status={self.status!r})>"
