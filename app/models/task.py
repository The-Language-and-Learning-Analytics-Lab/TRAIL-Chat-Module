from datetime import datetime
from app.extensions import db

class Task(db.Model):
    __tablename__ = "Task_Manage_task"

    id                = db.Column(db.BigInteger, primary_key=True)
    task_name         = db.Column(db.String(255), nullable=False)
    task_description  = db.Column(db.Text,      nullable=True)
    task_requirements = db.Column(db.Text,      nullable=True)
    team_size         = db.Column(db.Integer,   nullable=True)
    time_limit        = db.Column(db.Integer,   nullable=True)
    ai_name           = db.Column(db.String(255), nullable=True)

    # adjust 'AI_Manage_customai.id' to your actual AI‐table/column if different
    ai_selection_id   = db.Column(
                           db.BigInteger, 
                           db.ForeignKey("AI_Manage_customai.id"),
                           nullable=True
                       )

    # adjust accounts_customuser.id if your Users table is named differently
    created_by_id     = db.Column(
                           db.BigInteger,
                           db.ForeignKey("accounts_customuser.id"),
                           nullable=False
                       )

    start_time        = db.Column(db.DateTime(timezone=True), nullable=True)
    end_time          = db.Column(db.DateTime(timezone=True), nullable=True)
    max_participants  = db.Column(db.Integer,   nullable=True)
    status            = db.Column(db.String(50), nullable=True)

    chatroom_link     = db.Column(db.String(255), nullable=True)
    invitation_link   = db.Column(db.String(255), nullable=True)
    pre_survey_link   = db.Column(db.String(255), nullable=True)
    post_survey_link  = db.Column(db.String(255), nullable=True)
    image             = db.Column(db.String(255), nullable=True)

    # --- relationships ---
    created_by = db.relationship(
        "User",
        backref=db.backref("tasks_created", lazy="dynamic")
    )

    ai_selection = db.relationship(
        "CustomAI",                 # or whatever your AI‐model class is called
        backref=db.backref("tasks", lazy="dynamic")
    )

    def __repr__(self):
        return (
            f"<Task(id={self.id}, "
            f"name={self.task_name!r}, "
            f"status={self.status!r})>"
        )