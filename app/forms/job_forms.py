from flask_wtf import FlaskForm
from wtforms import (
    DecimalField, SelectField, SelectMultipleField,
    StringField, SubmitField, TextAreaField,
)
from wtforms.validators import (
    DataRequired, InputRequired, Length, NumberRange, Optional, ValidationError,
)

from app.models import Skill


class JobForm(FlaskForm):
    title = StringField("Job title", validators=[DataRequired(), Length(max=200)])
    location = StringField("Location", validators=[Length(max=120)])
    job_type = SelectField(
        "Job type",
        choices=[("full_time", "Full time"), ("part_time", "Part time"),
                 ("internship", "Internship"), ("contract", "Contract")],
    )
    min_experience = DecimalField(
        "Minimum experience (years)", places=1, default=0,
        validators=[InputRequired(), NumberRange(min=0, max=50)],
    )
    max_experience = DecimalField(
        "Maximum experience (years, optional)", places=1,
        validators=[Optional(), NumberRange(min=0, max=50)],
    )
    status = SelectField(
        "Status",
        choices=[("open", "Open (visible to candidates)"),
                 ("draft", "Draft (hidden)"),
                 ("closed", "Closed (hidden)")],
    )
    description = TextAreaField(
        "Job description", validators=[DataRequired(), Length(min=30, max=10000)]
    )
    skills = SelectMultipleField("Required skills", coerce=int)
    extra_skills = StringField(
        "Other skills (comma-separated)", validators=[Length(max=300)]
    )
    submit = SubmitField("Save job")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.skills.choices = [(s.id, s.name) for s in Skill.query.order_by(Skill.name)]

    def validate_skills(self, field):
        if not field.data and not (self.extra_skills.data or "").strip():
            raise ValidationError("Select at least one skill, or type your own below.")

    def validate_max_experience(self, field):
        low = self.min_experience.data
        if field.data is not None and low is not None and field.data < low:
            raise ValidationError("Maximum must be greater than or equal to the minimum.")