from sqlalchemy import CheckConstraint
from sqlalchemy.orm import backref
from app.extensions import db

class CustomAI(db.Model):
    __tablename__ = "AI_Manage_customai"
    __table_args__ = (
        CheckConstraint("adjustment BETWEEN 0 AND 2",   name="ck_customai_adjustment"),
        CheckConstraint("self_esteem BETWEEN 0 AND 2",  name="ck_customai_self_esteem"),
        CheckConstraint("dominance BETWEEN 0 AND 2",    name="ck_customai_dominance"),
        CheckConstraint("affiliation BETWEEN 0 AND 2",  name="ck_customai_affiliation"),
        CheckConstraint("social_perceptiveness BETWEEN 0 AND 2", name="ck_customai_social_perceptiveness"),
        CheckConstraint("expressivity BETWEEN 0 AND 2", name="ck_customai_expressivity"),
        CheckConstraint("flexibility BETWEEN 0 AND 2",  name="ck_customai_flexibility"),
        CheckConstraint("trust BETWEEN 0 AND 2",        name="ck_customai_trust"),
        CheckConstraint("cooperation BETWEEN 0 AND 2",  name="ck_customai_cooperation"),
        CheckConstraint("dependability BETWEEN 0 AND 2", name="ck_customai_dependability"),
        CheckConstraint("dutifulness BETWEEN 0 AND 2",  name="ck_customai_dutifulness"),
        CheckConstraint("achievement BETWEEN 0 AND 2",   name="ck_customai_achievement"),
    )

    id            = db.Column(db.BigInteger, primary_key=True)
    name          = db.Column(db.String(100), unique=True, nullable=False)

    # Emotional Stability
    adjustment    = db.Column(db.Integer, default=1, nullable=False)
    self_esteem   = db.Column(db.Integer, default=1, nullable=False)

    # Extraversion
    dominance             = db.Column(db.Integer, default=1, nullable=False)
    affiliation           = db.Column(db.Integer, default=1, nullable=False)
    social_perceptiveness = db.Column(db.Integer, default=1, nullable=False)
    expressivity          = db.Column(db.Integer, default=1, nullable=False)

    # Openness
    flexibility = db.Column(db.Integer, default=1, nullable=False)

    # Agreeableness
    trust       = db.Column(db.Integer, default=1, nullable=False)
    cooperation = db.Column(db.Integer, default=1, nullable=False)

    # Conscientiousness
    dependability = db.Column(db.Integer, default=1, nullable=False)
    dutifulness   = db.Column(db.Integer, default=1, nullable=False)
    achievement    = db.Column(db.Integer, default=1, nullable=False)

    # Link to the user who created this AI
    created_by_id = db.Column(
        db.BigInteger,
        db.ForeignKey("accounts_customuser.id"),
        nullable=True
    )

    avatar      = db.Column(db.String(255), nullable=True)
    description = db.Column(db.String(2000), nullable=True)

    # --- relationships ---
    created_by = db.relationship(
        "User",
        backref=backref("custom_ais", lazy="dynamic")
    )

    def __repr__(self):
        return f"<CustomAI(id={self.id}, name={self.name!r})>"