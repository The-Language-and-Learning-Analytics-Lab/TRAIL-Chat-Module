from datetime import datetime
from app.extensions import db

class TeamAssignment(db.Model):
    __tablename__ = "Task_Manage_teamassignment"

    id                = db.Column(db.BigInteger, primary_key=True)
    task_id           = db.Column(
                           db.BigInteger,
                           db.ForeignKey("Task_Manage_task.id"),
                           nullable=False
                       )
    participant_id    = db.Column(
                           db.BigInteger,
                           db.ForeignKey("accounts_customuser.id"),
                           nullable=False
                       )
    team_number       = db.Column(db.Integer, nullable=False)
    team_start_time   = db.Column(db.DateTime(timezone=True), nullable=True)
    team_end_time     = db.Column(db.DateTime(timezone=True), nullable=True)
    image             = db.Column(db.String(100), nullable=True)

    __table_args__ = (
        # Enforce unique_together = ("task", "participant")
        db.UniqueConstraint("task_id", "participant_id", name="_task_participant_uc"),
    )

    # --- Relationships ---
    task = db.relationship(
        "Task",
        backref=db.backref("team_assignments", lazy="dynamic")
    )
    participant = db.relationship(
        "User",
        backref=db.backref("team_assignments", lazy="dynamic")
    )

    def __repr__(self):
        return (
            f"<TeamAssignment(id={self.id}, "
            f"task_id={self.task_id}, "
            f"team={self.team_number}, "
            f"participant_id={self.participant_id})>"
        )

    @property
    def room_code(self):
        return f"task{self.task_id}_team{self.team_number}"

    @classmethod
    def get_team_for_participant(cls, session, participant, task):
        """
        Get a participant's team info for a given task.
        Returns a dict with team_number, start and end times, or None if not assigned.
        """
        assignment = (
            session.query(cls)
            .filter_by(participant_id=participant.id, task_id=task.id)
            .first()
        )
        if not assignment:
            return None
        return {
            "team_number":     assignment.team_number,
            "team_start_time": assignment.team_start_time,
            "team_end_time":   assignment.team_end_time,
        }