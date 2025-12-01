from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField, SelectField, TextAreaField, IntegerField, DateField, TimeField, BooleanField
from wtforms.validators import DataRequired, Email, Length, NumberRange, ValidationError
from datetime import date, time

class LoginForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired(), Length(min=4, max=80)])
    password = PasswordField('Password', validators=[DataRequired()])
    remember = BooleanField('Remember Me', default=False)
    submit = SubmitField('Login')

class PatientRegistrationForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired(), Length(min=4, max=80)])
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired(), Length(min=6)])
    confirm_password = PasswordField('Confirm Password', validators=[DataRequired()])
    name = StringField('Full Name', validators=[DataRequired(), Length(max=100)])
    age = IntegerField('Age', validators=[DataRequired(), NumberRange(min=1, max=150)])
    gender = SelectField('Gender', choices=[('Male', 'Male'), ('Female', 'Female'), ('Other', 'Other')], validators=[DataRequired()])
    phone = StringField('Phone', validators=[DataRequired(), Length(min=10, max=15)])
    address = TextAreaField('Address', validators=[DataRequired()])
    submit = SubmitField('Register')
    
    def validate_confirm_password(self, field):
        if field.data != self.password.data:
            raise ValidationError('Passwords must match')

class DoctorForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired(), Length(min=4, max=80)])
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired(), Length(min=6)])
    name = StringField('Full Name', validators=[DataRequired(), Length(max=100)])
    specialization = SelectField('Specialization', choices=[], validators=[DataRequired()])
    qualification = StringField('Qualification', validators=[DataRequired(), Length(max=200)])
    experience = IntegerField('Experience (years)', validators=[DataRequired(), NumberRange(min=0, max=50)])
    phone = StringField('Phone', validators=[DataRequired(), Length(min=10, max=15)])
    submit = SubmitField('Add Doctor')

class DoctorUpdateForm(FlaskForm):
    name = StringField('Full Name', validators=[DataRequired(), Length(max=100)])
    specialization = SelectField('Specialization', choices=[], validators=[DataRequired()])
    qualification = StringField('Qualification', validators=[DataRequired(), Length(max=200)])
    experience = IntegerField('Experience (years)', validators=[DataRequired(), NumberRange(min=0, max=50)])
    phone = StringField('Phone', validators=[DataRequired(), Length(min=10, max=15)])
    email = StringField('Email', validators=[DataRequired(), Email()])
    submit = SubmitField('Update Doctor')

class PatientUpdateForm(FlaskForm):
    name = StringField('Full Name', validators=[DataRequired(), Length(max=100)])
    age = IntegerField('Age', validators=[DataRequired(), NumberRange(min=1, max=150)])
    gender = SelectField('Gender', choices=[('Male', 'Male'), ('Female', 'Female'), ('Other', 'Other')], validators=[DataRequired()])
    phone = StringField('Phone', validators=[DataRequired(), Length(min=10, max=15)])
    address = TextAreaField('Address', validators=[DataRequired()])
    submit = SubmitField('Update Profile')

class AppointmentForm(FlaskForm):
    date = DateField('Date', validators=[DataRequired()], default=date.today)
    time = TimeField('Time', validators=[DataRequired()], default=time(9, 0))
    reason = TextAreaField('Reason for Visit', validators=[DataRequired()])
    submit = SubmitField('Book Appointment')
    
    def validate_date(self, field):
        if field.data and field.data < date.today():
            raise ValidationError('Appointment date cannot be in the past')

class TreatmentForm(FlaskForm):
    diagnosis = TextAreaField('Diagnosis', validators=[DataRequired()])
    prescription = TextAreaField('Prescription', validators=[DataRequired()])
    notes = TextAreaField('Notes', validators=[])
    submit = SubmitField('Complete Appointment')

class DepartmentForm(FlaskForm):
    name = StringField('Department Name', validators=[DataRequired(), Length(max=100)])
    description = TextAreaField('Description', validators=[DataRequired()])
    submit = SubmitField('Add Department')

class SearchForm(FlaskForm):
    query = StringField('Search', validators=[DataRequired()])
    search_type = SelectField('Search Type', 
                             choices=[('all', 'All'), ('doctor', 'Doctors'), ('patient', 'Patients')],
                             default='all')
    submit = SubmitField('Search')

