from flask_wtf import FlaskForm
from flask_wtf.file import FileAllowed, FileField, FileRequired
from wtforms import DecimalField, IntegerField, StringField, SubmitField
from wtforms.validators import DataRequired, Length, NumberRange, Optional, Regexp


class ProfileForm(FlaskForm):
    full_name = StringField("Full name", validators=[DataRequired(), Length(max=150)])
    phone = StringField(
        "Phone",
        validators=[Optional(), Regexp(r"^[0-9+\-\s()]{7,20}$", message="Enter a valid phone number.")],
    )
    location = StringField("Location", validators=[Length(max=120)])
    headline = StringField("Headline (e.g. Python developer, fresher)", validators=[Length(max=200)])
    degree = StringField("Degree", validators=[Length(max=150)])
    institution = StringField("College / University", validators=[Length(max=200)])
    graduation_year = IntegerField(
        "Graduation year", validators=[Optional(), NumberRange(min=1980, max=2040)]
    )
    experience_years = DecimalField(
        "Work experience (years)", places=1,
        validators=[Optional(), NumberRange(min=0, max=50)],
    )
    submit = SubmitField("Save profile")


class ResumeUploadForm(FlaskForm):
    resume = FileField(
        "Resume (PDF, max 5 MB)",
        validators=[FileRequired(), FileAllowed(["pdf"], "Only PDF files are allowed.")],
    )
    submit = SubmitField("Upload")