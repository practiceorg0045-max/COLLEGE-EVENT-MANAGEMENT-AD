
document.addEventListener("DOMContentLoaded", function () {

    // Confirm event deletion
    document.querySelectorAll(".delete-form").forEach(form => {
        form.addEventListener("submit", function (event) {
            if (!confirm("Are you sure you want to delete this event?")) {
                event.preventDefault();
            }
        });
    });

    // Confirm registration cancellation
    document.querySelectorAll(".cancel-form").forEach(form => {
        form.addEventListener("submit", function (event) {
            if (!confirm("Do you want to cancel your registration?")) {
                event.preventDefault();
            }
        });
    });

    // Automatically hide notifications
    document.querySelectorAll(".alert").forEach(alert => {
        setTimeout(() => {
            alert.style.transition = "opacity 0.5s";
            alert.style.opacity = "0";

            setTimeout(() => alert.remove(), 500);
        }, 4000);
    });

    // Form validation
    document.querySelectorAll("form").forEach(form => {
        form.addEventListener("submit", function (event) {
            if (!form.checkValidity()) {
                event.preventDefault();
                form.reportValidity();
            }
        });
    });

});
