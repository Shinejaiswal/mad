// Client-side form validation
document.addEventListener('DOMContentLoaded', function() {
    // Set minimum date for appointment date fields
    const dateInputs = document.querySelectorAll('input[type="date"]');
    const today = new Date().toISOString().split('T')[0];
    
    dateInputs.forEach(input => {
        if (input.name === 'date' || input.id === 'date') {
            input.setAttribute('min', today);
            
            // Add validation on change
            input.addEventListener('change', function() {
                if (this.value < today) {
                    this.setCustomValidity('Appointment date cannot be in the past');
                } else {
                    this.setCustomValidity('');
                }
            });
        }
    });
    
    // Password confirmation validation
    const passwordFields = document.querySelectorAll('input[type="password"]');
    const confirmPassword = document.querySelector('input[name="confirm_password"]');
    const password = document.querySelector('input[name="password"]');
    
    if (confirmPassword && password) {
        confirmPassword.addEventListener('input', function() {
            if (this.value !== password.value) {
                this.setCustomValidity('Passwords must match');
            } else {
                this.setCustomValidity('');
            }
        });
    }
});

