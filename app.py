from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, session
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from datetime import datetime, timedelta
import os
from models import db, User, Doctor, Patient, Appointment, Treatment, Department, DoctorAvailability
from sqlalchemy import or_
from forms import LoginForm, PatientRegistrationForm, DoctorForm, AppointmentForm, TreatmentForm, DepartmentForm, PatientUpdateForm, DoctorUpdateForm, SearchForm

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-change-in-production'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///hospital.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'
login_manager.login_message = 'Please log in to access this page.'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

def init_db():
    with app.app_context():
        db.create_all()
        
        admin = User.query.filter_by(username='admin', role='admin').first()
        if not admin:
            admin = User(
                username='admin',
                email='admin@hospital.com',
                password=generate_password_hash('admin123'),
                role='admin'
            )
            db.session.add(admin)
            db.session.commit()
        
        if Department.query.count() == 0:
            departments = [
                Department(name='Cardiology', description='Heart and cardiovascular system'),
                Department(name='Neurology', description='Brain and nervous system'),
                Department(name='Pediatrics', description='Children\'s health'),
                Department(name='Orthopedics', description='Bones and joints'),
                Department(name='Dermatology', description='Skin conditions'),
                Department(name='General Medicine', description='General health and wellness')
            ]
            for dept in departments:
                db.session.add(dept)
            db.session.commit()
            print("Default departments created")

# Routes
@app.route('/')
def index():
    if current_user.is_authenticated:
        if current_user.role == 'admin':
            return redirect(url_for('admin_dashboard'))
        elif current_user.role == 'doctor':
            return redirect(url_for('doctor_dashboard'))
        elif current_user.role == 'patient':
            return redirect(url_for('patient_dashboard'))
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(username=form.username.data).first()
        if user and check_password_hash(user.password, form.password.data):
            login_user(user, remember=form.remember.data)
            next_page = request.args.get('next')
            if next_page:
                return redirect(next_page)
            if user.role == 'admin':
                return redirect(url_for('admin_dashboard'))
            elif user.role == 'doctor':
                return redirect(url_for('doctor_dashboard'))
            elif user.role == 'patient':
                return redirect(url_for('patient_dashboard'))
        else:
            flash('Invalid username or password', 'danger')
    return render_template('login.html', form=form)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    
    form = PatientRegistrationForm()
    if form.validate_on_submit():
        # check for duplicate username/email
        if User.query.filter_by(username=form.username.data).first():
            flash('Username already exists', 'danger')
            return render_template('register.html', form=form)
        if User.query.filter_by(email=form.email.data).first():
            flash('Email already exists', 'danger')
            return render_template('register.html', form=form)
        
        user = User(
            username=form.username.data,
            email=form.email.data,
            password=generate_password_hash(form.password.data),
            role='patient'
        )
        db.session.add(user)
        db.session.flush()
        
        patient = Patient(
            user_id=user.id,
            name=form.name.data,
            age=form.age.data,
            gender=form.gender.data,
            phone=form.phone.data,
            address=form.address.data
        )
        db.session.add(patient)
        db.session.commit()
        
        flash('Registration successful! Please log in.', 'success')
        return redirect(url_for('login'))
    return render_template('register.html', form=form)

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out', 'info')
    return redirect(url_for('index'))

# Admin Routes
@app.route('/admin/dashboard')
@login_required
def admin_dashboard():
    if current_user.role != 'admin':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    total_doctors = Doctor.query.count()
    total_patients = Patient.query.count()
    total_appointments = Appointment.query.count()
    upcoming_appointments = Appointment.query.filter(
        Appointment.status == 'Booked',
        Appointment.date >= datetime.now().date()
    ).count()
    
    booked_count = Appointment.query.filter_by(status='Booked').count()
    completed_count = Appointment.query.filter_by(status='Completed').count()
    cancelled_count = Appointment.query.filter_by(status='Cancelled').count()
    
    from collections import defaultdict
    month_counts = defaultdict(int)
    month_labels = []
    
    six_months_ago = datetime.now() - timedelta(days=180)
    recent_appointments = Appointment.query.filter(
        Appointment.created_at >= six_months_ago
    ).all()
    
    for apt in recent_appointments:
        month_key = apt.created_at.strftime('%b %Y')
        month_counts[month_key] += 1
    
    sorted_months = sorted(month_counts.items(), key=lambda x: datetime.strptime(x[0], '%b %Y'))
    month_labels = [m[0] for m in sorted_months[-6:]]
    month_values = [month_counts[m] for m in month_labels]
    
    if not month_labels:
        month_labels = ['No Data']
        month_values = [0]
    
    return render_template('admin/dashboard.html',
                         total_doctors=total_doctors,
                         total_patients=total_patients,
                         total_appointments=total_appointments,
                         upcoming_appointments=upcoming_appointments,
                         booked_count=booked_count,
                         completed_count=completed_count,
                         cancelled_count=cancelled_count,
                         month_labels=month_labels,
                         month_counts=month_values)

@app.route('/admin/doctors')
@login_required
def admin_doctors():
    if current_user.role != 'admin':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    doctors = Doctor.query.all()
    return render_template('admin/doctors.html', doctors=doctors)

@app.route('/admin/doctors/add', methods=['GET', 'POST'])
@login_required
def add_doctor():
    if current_user.role != 'admin':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    form = DoctorForm()
    departments = Department.query.all()
    form.specialization.choices = [(dept.name, dept.name) for dept in departments]
    
    if form.validate_on_submit():
        # check duplicates
        if User.query.filter_by(username=form.username.data).first():
            flash('Username already exists', 'danger')
            return render_template('admin/add_doctor.html', form=form)
        if User.query.filter_by(email=form.email.data).first():
            flash('Email already exists', 'danger')
            return render_template('admin/add_doctor.html', form=form)
        
        user = User(
            username=form.username.data,
            email=form.email.data,
            password=generate_password_hash(form.password.data),
            role='doctor'
        )
        db.session.add(user)
        db.session.flush()
        
        doctor = Doctor(
            user_id=user.id,
            name=form.name.data,
            specialization=form.specialization.data,
            qualification=form.qualification.data,
            experience=form.experience.data,
            phone=form.phone.data,
            email=form.email.data
        )
        db.session.add(doctor)
        db.session.flush()
        
        department = Department.query.filter_by(name=form.specialization.data).first()
        if department:
            department.doctors_registered = Doctor.query.filter_by(specialization=form.specialization.data).count()
        
        db.session.commit()
        flash('Doctor added successfully', 'success')
        return redirect(url_for('admin_doctors'))
    
    return render_template('admin/add_doctor.html', form=form)

@app.route('/admin/doctors/<int:doctor_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_doctor(doctor_id):
    if current_user.role != 'admin':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    doctor = Doctor.query.get_or_404(doctor_id)
    form = DoctorUpdateForm(obj=doctor)
    
    departments = Department.query.all()
    form.specialization.choices = [(dept.name, dept.name) for dept in departments]
    
    if form.validate_on_submit():
        old_specialization = doctor.specialization
        doctor.name = form.name.data
        doctor.specialization = form.specialization.data
        doctor.qualification = form.qualification.data
        doctor.experience = form.experience.data
        doctor.phone = form.phone.data
        doctor.email = form.email.data
        
        db.session.flush()
        
        if old_specialization != form.specialization.data:
            old_dept = Department.query.filter_by(name=old_specialization).first()
            if old_dept:
                old_dept.doctors_registered = Doctor.query.filter_by(specialization=old_specialization).count()
            
            new_dept = Department.query.filter_by(name=form.specialization.data).first()
            if new_dept:
                new_dept.doctors_registered = Doctor.query.filter_by(specialization=form.specialization.data).count()
        
        db.session.commit()
        flash('Doctor updated successfully', 'success')
        return redirect(url_for('admin_doctors'))
    
    return render_template('admin/edit_doctor.html', form=form, doctor=doctor)

@app.route('/admin/doctors/<int:doctor_id>/delete', methods=['POST'])
@login_required
def delete_doctor(doctor_id):
    if current_user.role != 'admin':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    doctor = Doctor.query.get_or_404(doctor_id)
    user = User.query.get(doctor.user_id)
    specialization = doctor.specialization
    
    appointments = Appointment.query.filter_by(doctor_id=doctor_id).all()
    if appointments:
        flash('Cannot delete doctor with existing appointments', 'danger')
        return redirect(url_for('admin_doctors'))
    
    db.session.delete(doctor)
    if user:
        db.session.delete(user)
    db.session.flush()
    
    department = Department.query.filter_by(name=specialization).first()
    if department:
        department.doctors_registered = Doctor.query.filter_by(specialization=specialization).count()
    
    db.session.commit()
    flash('Doctor deleted successfully', 'success')
    return redirect(url_for('admin_doctors'))

@app.route('/admin/patients')
@login_required
def admin_patients():
    if current_user.role != 'admin':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    patients = Patient.query.all()
    return render_template('admin/patients.html', patients=patients)

@app.route('/admin/patients/<int:patient_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_patient(patient_id):
    if current_user.role != 'admin':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    patient = Patient.query.get_or_404(patient_id)
    form = PatientUpdateForm(obj=patient)
    
    if form.validate_on_submit():
        patient.name = form.name.data
        patient.age = form.age.data
        patient.gender = form.gender.data
        patient.phone = form.phone.data
        patient.address = form.address.data
        
        db.session.commit()
        flash('Patient updated successfully', 'success')
        return redirect(url_for('admin_patients'))
    
    return render_template('admin/edit_patient.html', form=form, patient=patient)

@app.route('/admin/patients/<int:patient_id>/delete', methods=['POST'])
@login_required
def delete_patient(patient_id):
    if current_user.role != 'admin':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    patient = Patient.query.get_or_404(patient_id)
    user = User.query.get(patient.user_id)
    
    appointments = Appointment.query.filter_by(patient_id=patient_id).all()
    if appointments:
        flash('Cannot delete patient with existing appointments', 'danger')
        return redirect(url_for('admin_patients'))
    
    db.session.delete(patient)
    if user:
        db.session.delete(user)
    db.session.commit()
    flash('Patient deleted successfully', 'success')
    return redirect(url_for('admin_patients'))

@app.route('/admin/appointments')
@login_required
def admin_appointments():
    if current_user.role != 'admin':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    appointments = Appointment.query.order_by(Appointment.date.desc(), Appointment.time.desc()).all()
    return render_template('admin/appointments.html', appointments=appointments)

@app.route('/admin/search', methods=['GET', 'POST'])
@login_required
def admin_search():
    if current_user.role != 'admin':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    form = SearchForm()
    results = {'doctors': [], 'patients': []}
    
    if form.validate_on_submit():
        query = form.query.data.lower()
        search_type = form.search_type.data
        
        if search_type == 'doctor' or search_type == 'all':
            doctors = Doctor.query.filter(
                or_(
                    db.func.lower(Doctor.name).like(f'%{query.lower()}%'),
                    db.func.lower(Doctor.specialization).like(f'%{query.lower()}%')
                )
            ).all()
            results['doctors'] = doctors
        
        if search_type == 'patient' or search_type == 'all':
            patients = Patient.query.filter(
                or_(
                    db.func.lower(Patient.name).like(f'%{query.lower()}%'),
                    Patient.phone.like(f'%{query}%')  # phone search doesn't need lower
                )
            ).all()
            results['patients'] = patients
    
    return render_template('admin/search.html', form=form, results=results)

# Doctor Routes
@app.route('/doctor/dashboard')
@login_required
def doctor_dashboard():
    if current_user.role != 'doctor':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    doctor = Doctor.query.filter_by(user_id=current_user.id).first()
    if not doctor:
        flash('Doctor profile not found', 'danger')
        return redirect(url_for('logout'))
    
    today = datetime.now().date()
    week_end = today + timedelta(days=7)
    
    today_appointments = Appointment.query.filter(
        Appointment.doctor_id == doctor.id,
        Appointment.date == today,
        Appointment.status == 'Booked'
    ).order_by(Appointment.time).all()
    
    week_appointments = Appointment.query.filter(
        Appointment.doctor_id == doctor.id,
        Appointment.date >= today,
        Appointment.date <= week_end,
        Appointment.status == 'Booked'
    ).order_by(Appointment.date, Appointment.time).all()
    
    patient_ids = db.session.query(Appointment.patient_id).filter_by(doctor_id=doctor.id).distinct().all()
    assigned_patients = Patient.query.filter(Patient.id.in_([p[0] for p in patient_ids])).all()
    
    return render_template('doctor/dashboard.html',
                         doctor=doctor,
                         today_appointments=today_appointments,
                         week_appointments=week_appointments,
                         assigned_patients=assigned_patients)

@app.route('/doctor/appointments')
@login_required
def doctor_appointments():
    if current_user.role != 'doctor':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    doctor = Doctor.query.filter_by(user_id=current_user.id).first()
    if not doctor:
        flash('Doctor profile not found', 'danger')
        return redirect(url_for('logout'))
    
    appointments = Appointment.query.filter_by(doctor_id=doctor.id).order_by(
        Appointment.date.desc(), Appointment.time.desc()
    ).all()
    
    return render_template('doctor/appointments.html', appointments=appointments, doctor=doctor)

@app.route('/doctor/appointments/<int:appointment_id>/complete', methods=['GET', 'POST'])
@login_required
def complete_appointment(appointment_id):
    if current_user.role != 'doctor':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    doctor = Doctor.query.filter_by(user_id=current_user.id).first()
    appointment = Appointment.query.get_or_404(appointment_id)
    
    if appointment.doctor_id != doctor.id:
        flash('Access denied', 'danger')
        return redirect(url_for('doctor_appointments'))
    
    form = TreatmentForm()
    if form.validate_on_submit():
        treatment = Treatment.query.filter_by(appointment_id=appointment_id).first()
        if treatment:
            treatment.diagnosis = form.diagnosis.data
            treatment.prescription = form.prescription.data
            treatment.notes = form.notes.data
        else:
            treatment = Treatment(
                appointment_id=appointment_id,
                diagnosis=form.diagnosis.data,
                prescription=form.prescription.data,
                notes=form.notes.data
            )
            db.session.add(treatment)
        
        appointment.status = 'Completed'
        db.session.commit()
        flash('Appointment marked as completed', 'success')
        return redirect(url_for('doctor_appointments'))
    
    treatment = Treatment.query.filter_by(appointment_id=appointment_id).first()
    if treatment:
        form.diagnosis.data = treatment.diagnosis
        form.prescription.data = treatment.prescription
        form.notes.data = treatment.notes
    
    return render_template('doctor/complete_appointment.html', form=form, appointment=appointment)

@app.route('/doctor/appointments/<int:appointment_id>/cancel', methods=['POST'])
@login_required
def cancel_appointment_doctor(appointment_id):
    if current_user.role != 'doctor':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    doctor = Doctor.query.filter_by(user_id=current_user.id).first()
    appointment = Appointment.query.get_or_404(appointment_id)
    
    if appointment.doctor_id != doctor.id:
        flash('Access denied', 'danger')
        return redirect(url_for('doctor_appointments'))
    
    appointment.status = 'Cancelled'
    db.session.commit()
    flash('Appointment cancelled', 'success')
    return redirect(url_for('doctor_appointments'))

@app.route('/doctor/patients/<int:patient_id>/history')
@login_required
def doctor_patient_history(patient_id):
    if current_user.role != 'doctor':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    doctor = Doctor.query.filter_by(user_id=current_user.id).first()
    patient = Patient.query.get_or_404(patient_id)
    
    appointments = Appointment.query.filter_by(
        doctor_id=doctor.id,
        patient_id=patient_id
    ).order_by(Appointment.date.desc(), Appointment.time.desc()).all()
    
    treatments = {}
    for apt in appointments:
        treatment = Treatment.query.filter_by(appointment_id=apt.id).first()
        if treatment:
            treatments[apt.id] = treatment
    
    return render_template('doctor/patient_history.html',
                         patient=patient,
                         appointments=appointments,
                         treatments=treatments)

@app.route('/doctor/availability', methods=['GET', 'POST'])
@login_required
def doctor_availability():
    if current_user.role != 'doctor':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    doctor = Doctor.query.filter_by(user_id=current_user.id).first()
    if not doctor:
        flash('Doctor profile not found', 'danger')
        return redirect(url_for('logout'))
    
    if request.method == 'POST':
        today = datetime.now().date()
        week_end = today + timedelta(days=7)
        DoctorAvailability.query.filter(
            DoctorAvailability.doctor_id == doctor.id,
            DoctorAvailability.date >= today,
            DoctorAvailability.date <= week_end
        ).delete()
        
        days = request.form.getlist('days[]')
        start_time = request.form.get('start_time')
        end_time = request.form.get('end_time')
        
        if days and start_time and end_time:
            start = datetime.strptime(start_time, '%H:%M').time()
            end = datetime.strptime(end_time, '%H:%M').time()
            
            for day_offset in days:
                try:
                    day_offset = int(day_offset)
                    avail_date = today + timedelta(days=day_offset)
                    if avail_date <= week_end:
                        availability = DoctorAvailability(
                            doctor_id=doctor.id,
                            date=avail_date,
                            start_time=start,
                            end_time=end,
                            is_available=True
                        )
                        db.session.add(availability)
                except ValueError:
                    continue
            
            db.session.commit()
            flash('Availability updated successfully', 'success')
        else:
            flash('Please select days and time slots', 'warning')
        
        return redirect(url_for('doctor_availability'))
    
    today = datetime.now().date()
    week_end = today + timedelta(days=7)
    current_availability = DoctorAvailability.query.filter(
        DoctorAvailability.doctor_id == doctor.id,
        DoctorAvailability.date >= today,
        DoctorAvailability.date <= week_end
    ).order_by(DoctorAvailability.date, DoctorAvailability.start_time).all()
    
    return render_template('doctor/availability.html', doctor=doctor, availability=current_availability, today=today)

def get_doctor_availability_for_week(doctor_id):
    today = datetime.now().date()
    week_end = today + timedelta(days=7)
    availability = DoctorAvailability.query.filter(
        DoctorAvailability.doctor_id == doctor_id,
        DoctorAvailability.date >= today,
        DoctorAvailability.date <= week_end,
        DoctorAvailability.is_available == True
    ).order_by(DoctorAvailability.date, DoctorAvailability.start_time).all()
    
    availability_by_date = {}
    for avail in availability:
        date_str = avail.date.strftime('%Y-%m-%d')
        if date_str not in availability_by_date:
            availability_by_date[date_str] = []
        availability_by_date[date_str].append({
            'start': avail.start_time.strftime('%H:%M'),
            'end': avail.end_time.strftime('%H:%M')
        })
    
    return availability_by_date

# Patient Routes
@app.route('/patient/dashboard')
@login_required
def patient_dashboard():
    if current_user.role != 'patient':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    patient = Patient.query.filter_by(user_id=current_user.id).first()
    if not patient:
        flash('Patient profile not found', 'danger')
        return redirect(url_for('logout'))
    
    departments = Department.query.all()
    
    upcoming_appointments = Appointment.query.filter(
        Appointment.patient_id == patient.id,
        Appointment.status == 'Booked',
        Appointment.date >= datetime.now().date()
    ).order_by(Appointment.date, Appointment.time).all()
    
    past_appointments = Appointment.query.filter(
        Appointment.patient_id == patient.id,
        Appointment.status == 'Completed'
    ).order_by(Appointment.date.desc(), Appointment.time.desc()).all()
    
    treatments = {}
    for apt in past_appointments:
        treatment = Treatment.query.filter_by(appointment_id=apt.id).first()
        if treatment:
            treatments[apt.id] = treatment
    
    doctors_with_availability = []
    all_doctors = Doctor.query.all()
    for doc in all_doctors:
        availability = get_doctor_availability_for_week(doc.id)
        if availability:
            doctors_with_availability.append({
                'doctor': doc,
                'availability': availability
            })
    
    return render_template('patient/dashboard.html',
                         patient=patient,
                         departments=departments,
                         upcoming_appointments=upcoming_appointments,
                         past_appointments=past_appointments,
                         treatments=treatments,
                         doctors_with_availability=doctors_with_availability)

@app.route('/patient/doctors')
@login_required
def patient_doctors():
    if current_user.role != 'patient':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    specialization = request.args.get('specialization', '')
    search_query = request.args.get('search', '')
    
    query = Doctor.query
    if specialization:
        query = query.filter_by(specialization=specialization)
    if search_query:
        query = query.filter(db.func.lower(Doctor.name).like(f'%{search_query.lower()}%'))
    
    doctors = query.all()
    departments = Department.query.all()
    
    doctors_with_availability = []
    for doc in doctors:
        availability = get_doctor_availability_for_week(doc.id)
        doctors_with_availability.append({
            'doctor': doc,
            'availability': availability
        })
    
    return render_template('patient/doctors.html',
                         doctors=doctors_with_availability,
                         departments=departments,
                         selected_specialization=specialization,
                         search_query=search_query)

@app.route('/patient/appointments/book/<int:doctor_id>', methods=['GET', 'POST'])
@login_required
def book_appointment(doctor_id):
    if current_user.role != 'patient':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    patient = Patient.query.filter_by(user_id=current_user.id).first()
    doctor = Doctor.query.get_or_404(doctor_id)
    
    form = AppointmentForm()
    if form.validate_on_submit():
        existing = Appointment.query.filter_by(
            doctor_id=doctor_id,
            date=form.date.data,
            time=form.time.data,
            status='Booked'
        ).first()
        
        if existing:
            flash('This time slot is already booked. Please choose another time.', 'danger')
            return render_template('patient/book_appointment.html', form=form, doctor=doctor)
        
        appointment = Appointment(
            patient_id=patient.id,
            doctor_id=doctor_id,
            date=form.date.data,
            time=form.time.data,
            status='Booked',
            reason=form.reason.data
        )
        db.session.add(appointment)
        db.session.commit()
        flash('Appointment booked successfully', 'success')
        return redirect(url_for('patient_dashboard'))
    
    return render_template('patient/book_appointment.html', form=form, doctor=doctor)

@app.route('/patient/appointments/<int:appointment_id>/cancel', methods=['POST'])
@login_required
def cancel_appointment(appointment_id):
    if current_user.role != 'patient':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    patient = Patient.query.filter_by(user_id=current_user.id).first()
    appointment = Appointment.query.get_or_404(appointment_id)
    
    if appointment.patient_id != patient.id:
        flash('Access denied', 'danger')
        return redirect(url_for('patient_dashboard'))
    
    if appointment.status != 'Booked':
        flash('Only booked appointments can be cancelled', 'danger')
        return redirect(url_for('patient_dashboard'))
    
    appointment.status = 'Cancelled'
    db.session.commit()
    flash('Appointment cancelled', 'success')
    return redirect(url_for('patient_dashboard'))

@app.route('/patient/appointments/<int:appointment_id>/reschedule', methods=['GET', 'POST'])
@login_required
def reschedule_appointment(appointment_id):
    if current_user.role != 'patient':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    patient = Patient.query.filter_by(user_id=current_user.id).first()
    appointment = Appointment.query.get_or_404(appointment_id)
    
    if appointment.patient_id != patient.id:
        flash('Access denied', 'danger')
        return redirect(url_for('patient_dashboard'))
    
    if appointment.status != 'Booked':
        flash('Only booked appointments can be rescheduled', 'danger')
        return redirect(url_for('patient_dashboard'))
    
    form = AppointmentForm(obj=appointment)
    if form.validate_on_submit():
        existing = Appointment.query.filter(
            Appointment.doctor_id == appointment.doctor_id,
            Appointment.date == form.date.data,
            Appointment.time == form.time.data,
            Appointment.status == 'Booked',
            Appointment.id != appointment_id
        ).first()
        
        if existing:
            flash('This time slot is already booked. Please choose another time.', 'danger')
            return render_template('patient/reschedule_appointment.html', form=form, appointment=appointment)
        
        appointment.date = form.date.data
        appointment.time = form.time.data
        appointment.reason = form.reason.data
        db.session.commit()
        flash('Appointment rescheduled successfully', 'success')
        return redirect(url_for('patient_dashboard'))
    
    return render_template('patient/reschedule_appointment.html', form=form, appointment=appointment)

@app.route('/patient/profile/edit', methods=['GET', 'POST'])
@login_required
def edit_patient_profile():
    if current_user.role != 'patient':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    patient = Patient.query.filter_by(user_id=current_user.id).first()
    form = PatientUpdateForm(obj=patient)
    
    if form.validate_on_submit():
        patient.name = form.name.data
        patient.age = form.age.data
        patient.gender = form.gender.data
        patient.phone = form.phone.data
        patient.address = form.address.data
        
        db.session.commit()
        flash('Profile updated successfully', 'success')
        return redirect(url_for('patient_dashboard'))
    
    return render_template('patient/edit_profile.html', form=form, patient=patient)

@app.route('/patient/history')
@login_required
def patient_history():
    if current_user.role != 'patient':
        flash('Access denied', 'danger')
        return redirect(url_for('index'))
    
    patient = Patient.query.filter_by(user_id=current_user.id).first()
    
    appointments = Appointment.query.filter_by(patient_id=patient.id).order_by(
        Appointment.date.desc(), Appointment.time.desc()
    ).all()
    
    treatments = {}
    for apt in appointments:
        treatment = Treatment.query.filter_by(appointment_id=apt.id).first()
        if treatment:
            treatments[apt.id] = treatment
    
    return render_template('patient/history.html',
                         patient=patient,
                         appointments=appointments,
                         treatments=treatments)

# API Routes
@app.route('/api/appointments', methods=['GET'])
@login_required
def api_appointments():
    if current_user.role == 'admin':
        appointments = Appointment.query.all()
    elif current_user.role == 'doctor':
        doctor = Doctor.query.filter_by(user_id=current_user.id).first()
        if doctor:
            appointments = Appointment.query.filter_by(doctor_id=doctor.id).all()
        else:
            return jsonify({'error': 'Doctor profile not found'}), 404
    elif current_user.role == 'patient':
        patient = Patient.query.filter_by(user_id=current_user.id).first()
        if patient:
            appointments = Appointment.query.filter_by(patient_id=patient.id).all()
        else:
            return jsonify({'error': 'Patient profile not found'}), 404
    else:
        return jsonify({'error': 'Unauthorized'}), 403
    
    result = []
    for apt in appointments:
        result.append({
            'id': apt.id,
            'patient_name': apt.patient.name,
            'doctor_name': apt.doctor.name,
            'date': apt.date.strftime('%Y-%m-%d'),
            'time': apt.time.strftime('%H:%M'),
            'status': apt.status,
            'reason': apt.reason
        })
    
    return jsonify({'appointments': result})

@app.route('/api/appointments', methods=['POST'])
@login_required
def api_create_appointment():
    if current_user.role != 'patient':
        return jsonify({'error': 'Only patients can create appointments'}), 403
    
    data = request.get_json()
    patient = Patient.query.filter_by(user_id=current_user.id).first()
    if not patient:
        return jsonify({'error': 'Patient profile not found'}), 404
    
    if not all(k in data for k in ['doctor_id', 'date', 'time', 'reason']):
        return jsonify({'error': 'Missing required fields'}), 400
    
    existing = Appointment.query.filter_by(
        doctor_id=data['doctor_id'],
        date=datetime.strptime(data['date'], '%Y-%m-%d').date(),
        time=datetime.strptime(data['time'], '%H:%M').time(),
        status='Booked'
    ).first()
    
    if existing:
        return jsonify({'error': 'Time slot already booked'}), 409
    
    appointment = Appointment(
        patient_id=patient.id,
        doctor_id=data['doctor_id'],
        date=datetime.strptime(data['date'], '%Y-%m-%d').date(),
        time=datetime.strptime(data['time'], '%H:%M').time(),
        status='Booked',
        reason=data['reason']
    )
    db.session.add(appointment)
    db.session.commit()
    
    return jsonify({
        'message': 'Appointment created successfully',
        'appointment_id': appointment.id
    }), 201

@app.route('/api/appointments/<int:appointment_id>', methods=['GET'])
@login_required
def api_get_appointment(appointment_id):
    appointment = Appointment.query.get_or_404(appointment_id)
    
    if current_user.role == 'doctor':
        doctor = Doctor.query.filter_by(user_id=current_user.id).first()
        if doctor and appointment.doctor_id != doctor.id:
            return jsonify({'error': 'Unauthorized'}), 403
    elif current_user.role == 'patient':
        patient = Patient.query.filter_by(user_id=current_user.id).first()
        if patient and appointment.patient_id != patient.id:
            return jsonify({'error': 'Unauthorized'}), 403
    
    treatment = Treatment.query.filter_by(appointment_id=appointment_id).first()
    
    result = {
        'id': appointment.id,
        'patient_name': appointment.patient.name,
        'doctor_name': appointment.doctor.name,
        'date': appointment.date.strftime('%Y-%m-%d'),
        'time': appointment.time.strftime('%H:%M'),
        'status': appointment.status,
        'reason': appointment.reason
    }
    
    if treatment:
        result['treatment'] = {
            'diagnosis': treatment.diagnosis,
            'prescription': treatment.prescription,
            'notes': treatment.notes
        }
    
    return jsonify(result)

@app.route('/api/appointments/<int:appointment_id>', methods=['PUT'])
@login_required
def api_update_appointment(appointment_id):
    appointment = Appointment.query.get_or_404(appointment_id)
    data = request.get_json()
    
    if current_user.role == 'doctor':
        doctor = Doctor.query.filter_by(user_id=current_user.id).first()
        if not doctor or appointment.doctor_id != doctor.id:
            return jsonify({'error': 'Unauthorized'}), 403
    elif current_user.role == 'patient':
        patient = Patient.query.filter_by(user_id=current_user.id).first()
        if not patient or appointment.patient_id != patient.id:
            return jsonify({'error': 'Unauthorized'}), 403
    elif current_user.role != 'admin':
        return jsonify({'error': 'Unauthorized'}), 403
    
    if 'status' in data:
        appointment.status = data['status']
    
    if 'date' in data:
        appointment.date = datetime.strptime(data['date'], '%Y-%m-%d').date()
    
    if 'time' in data:
        appointment.time = datetime.strptime(data['time'], '%H:%M').time()
    
    db.session.commit()
    
    return jsonify({'message': 'Appointment updated successfully'})

@app.route('/api/appointments/<int:appointment_id>', methods=['DELETE'])
@login_required
def api_delete_appointment(appointment_id):
    appointment = Appointment.query.get_or_404(appointment_id)
    
    if current_user.role == 'patient':
        patient = Patient.query.filter_by(user_id=current_user.id).first()
        if not patient or appointment.patient_id != patient.id:
            return jsonify({'error': 'Unauthorized'}), 403
    elif current_user.role != 'admin':
        return jsonify({'error': 'Unauthorized'}), 403
    
    appointment.status = 'Cancelled'
    db.session.commit()
    
    return jsonify({'message': 'Appointment cancelled successfully'})

@app.route('/api/doctors', methods=['GET'])
def api_doctors():
    specialization = request.args.get('specialization', '')
    search = request.args.get('search', '')
    
    query = Doctor.query
    if specialization:
        query = query.filter_by(specialization=specialization)
    if search:
        query = query.filter(db.func.lower(Doctor.name).like(f'%{search.lower()}%'))
    
    doctors = query.all()
    result = []
    for doc in doctors:
        availability = get_doctor_availability_for_week(doc.id)
        result.append({
            'id': doc.id,
            'name': doc.name,
            'specialization': doc.specialization,
            'qualification': doc.qualification,
            'experience': doc.experience,
            'phone': doc.phone,
            'email': doc.email,
            'availability': availability
        })
    
    return jsonify({'doctors': result})

@app.route('/api/patients', methods=['GET'])
@login_required
def api_patients():
    if current_user.role != 'admin':
        return jsonify({'error': 'Unauthorized'}), 403
    
    patients = Patient.query.all()
    result = []
    for pat in patients:
        result.append({
            'id': pat.id,
            'name': pat.name,
            'age': pat.age,
            'gender': pat.gender,
            'phone': pat.phone,
            'address': pat.address
        })
    
    return jsonify({'patients': result})

@app.route('/api/stats', methods=['GET'])
@login_required
def api_stats():
    if current_user.role != 'admin':
        return jsonify({'error': 'Unauthorized'}), 403
    
    stats = {
        'total_doctors': Doctor.query.count(),
        'total_patients': Patient.query.count(),
        'total_appointments': Appointment.query.count(),
        'upcoming_appointments': Appointment.query.filter(
            Appointment.status == 'Booked',
            Appointment.date >= datetime.now().date()
        ).count(),
        'completed_appointments': Appointment.query.filter_by(status='Completed').count(),
        'cancelled_appointments': Appointment.query.filter_by(status='Cancelled').count()
    }
    
    return jsonify(stats)

if __name__ == '__main__':
    init_db()
    app.run(debug=True, port=5001)

