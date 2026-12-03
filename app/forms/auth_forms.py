import re

from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SelectField, SubmitField
from wtforms.validators import DataRequired, Email, EqualTo, Length, ValidationError

from app.models import User


class RegistrationForm(FlaskForm):
    role = SelectField(
        "I am registering as",
        choices=[("candidate", "A job seeker (Candidate)"),
                 ("recruiter", "A hiring professional (Recruiter)")],
    )
    full_name = StringField("Full name", validators=[DataRequired(), Length(max=150)])
    company_name = StringField("Company name", validators=[Length(max=200)])
    email = StringField("Email", validators=[DataRequired(), Email(), Length(max=255)])
    password = PasswordField("Password", validators=[DataRequired(), Length(min=8, max=128)])
    confirm_password = PasswordField(
        "Confirm password",
        validators=[DataRequired(), EqualTo("password", message="Passwords must match.")],
    )
    submit = SubmitField("Register")

    def validate_email(self, field):
        email = field.data.strip().lower()
        if User.query.filter_by(email=email).first():
            raise ValidationError("An account with this email already exists.")

    def validate_password(self, field):
        if not re.search(r"[A-Za-z]", field.data) or not re.search(r"\d", field.data):
            raise ValidationError("Password must contain at least one letter and one number.")

    def validate_company_name(self, field):
        if self.role.data == "recruiter" and not (field.data or "").strip():
            raise ValidationError("Company name is required for recruiters.")


class LoginForm(FlaskForm):
    email = StringField("Email", validators=[DataRequired(), Email()])
    password = PasswordField("Password", validators=[DataRequired()])
    submit = SubmitField("Log in")