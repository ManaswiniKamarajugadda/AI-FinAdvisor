document.addEventListener('DOMContentLoaded', function() {
    // 1. Auto-dismiss alerts
    const alerts = document.querySelectorAll('.alert');
    alerts.forEach(function(alert) {
        // Close button click
        const closeBtn = alert.querySelector('.alert-close');
        if (closeBtn) {
            closeBtn.addEventListener('click', function() {
                alert.style.opacity = '0';
                setTimeout(() => alert.remove(), 300);
            });
        }
        
        // Auto dismiss after 5s
        setTimeout(function() {
            if (alert.parentNode) {
                alert.style.transition = 'opacity 0.5s ease';
                alert.style.opacity = '0';
                setTimeout(() => alert.remove(), 500);
            }
        }, 5000);
    });

    // 2. Animate Circular Progress Gauges on Report Page
    const progressCircles = document.querySelectorAll('.circular-progress');
    progressCircles.forEach(function(circle) {
        const targetValue = parseInt(circle.getAttribute('data-value'), 10) || 0;
        const progressValueEl = circle.querySelector('.progress-value');
        
        let startValue = 0;
        let speed = 15; // ms per count
        
        if (targetValue === 0) {
            progressValueEl.textContent = '0%';
            circle.style.background = `conic-gradient(var(--gauge-bg) 0deg, var(--gauge-bg) 360deg)`;
            return;
        }

        let progress = setInterval(() => {
            startValue++;
            progressValueEl.textContent = `${startValue}%`;
            
            // Generate conic gradient angle
            let angle = startValue * 3.6;
            
            // Choose color based on score level
            let color = '#6366f1'; // primary
            if (startValue >= 80) color = '#10b981'; // green
            else if (startValue >= 50) color = '#3b82f6'; // blue
            else if (startValue >= 35) color = '#f59e0b'; // orange
            else color = '#ef4444'; // red

            circle.style.background = `conic-gradient(${color} ${angle}deg, var(--gauge-bg) ${angle}deg)`;

            if (startValue === targetValue) {
                clearInterval(progress);
            }
        }, speed);
    });

    // 3. Handle Logout Confirmation Popup Modal
    const logoutBtn = document.getElementById('logout-btn');
    const logoutModal = document.getElementById('logout-modal');
    const cancelLogout = document.getElementById('cancel-logout');

    if (logoutBtn && logoutModal) {
        logoutBtn.addEventListener('click', function(e) {
            e.preventDefault();
            logoutModal.style.display = 'flex';
            setTimeout(() => logoutModal.classList.add('active'), 10);
        });
    }

    if (cancelLogout && logoutModal) {
        cancelLogout.addEventListener('click', function() {
            logoutModal.classList.remove('active');
            setTimeout(() => logoutModal.style.display = 'none', 300);
        });
        
        // Click outside modal content to close
        logoutModal.addEventListener('click', function(e) {
            if (e.target === logoutModal) {
                logoutModal.classList.remove('active');
                setTimeout(() => logoutModal.style.display = 'none', 300);
            }
        });
    }

    // 4. Form Loading Overlay Trigger
    const financialForm = document.getElementById('financial-form-el');
    const loadingOverlay = document.getElementById('loading-overlay');
    
    if (financialForm && loadingOverlay) {
        financialForm.addEventListener('submit', function(e) {
            // Verify basic values before showing spinner
            const inputs = financialForm.querySelectorAll('input[type="number"]');
            let isValid = true;
            
            inputs.forEach(input => {
                const val = parseFloat(input.value);
                if (isNaN(val) || val < 0) {
                    isValid = false;
                }
            });

            if (isValid) {
                loadingOverlay.style.display = 'flex';
            }
        });
    }

    // 5. Copy Report Content to Clipboard
    const copyBtn = document.getElementById('copy-report-btn');
    if (copyBtn) {
        copyBtn.addEventListener('click', function() {
            const rawMarkdown = copyBtn.getAttribute('data-raw');
            if (rawMarkdown) {
                navigator.clipboard.writeText(rawMarkdown).then(function() {
                    const originalHTML = copyBtn.innerHTML;
                    copyBtn.innerHTML = '<i class="fas fa-check"></i> Copied!';
                    copyBtn.style.background = 'linear-gradient(135deg, #10b981 0%, #059669 100%)';
                    
                    setTimeout(() => {
                        copyBtn.innerHTML = originalHTML;
                        copyBtn.style.background = ''; // reset to CSS default
                    }, 2000);
                }).catch(function(err) {
                    console.error('Failed to copy text: ', err);
                });
            }
        });
    }

    // 6. Download/Print PDF
    const printBtn = document.getElementById('print-pdf-btn');
    if (printBtn) {
        printBtn.addEventListener('click', function() {
            window.print();
        });
    }

    // 7. Dark/Light Theme Toggle with LocalStorage Persistence
    const themeToggleBtn = document.getElementById('theme-toggle');
    if (themeToggleBtn) {
        // Function to set classes
        const applyTheme = (theme) => {
            if (theme === 'dark') {
                document.body.classList.add('dark-theme');
            } else {
                document.body.classList.remove('dark-theme');
            }
            updateCircularGaugesTheme();
        };

        // Check local storage or system preference
        const currentTheme = localStorage.getItem('theme');
        if (currentTheme) {
            applyTheme(currentTheme);
        } else {
            // Default to dark theme for maximum wow factor
            applyTheme('dark');
            localStorage.setItem('theme', 'dark');
        }

        // Toggle button click event listener
        themeToggleBtn.addEventListener('click', function() {
            document.body.classList.toggle('dark-theme');
            const theme = document.body.classList.contains('dark-theme') ? 'dark' : 'light';
            localStorage.setItem('theme', theme);
            updateCircularGaugesTheme();
        });
    }

    function updateCircularGaugesTheme() {
        const progressCircles = document.querySelectorAll('.circular-progress');
        progressCircles.forEach(function(circle) {
            const targetValue = parseInt(circle.getAttribute('data-value'), 10) || 0;
            if (targetValue === 0) return;
            
            let angle = targetValue * 3.6;
            let color = '#6366f1';
            if (targetValue >= 80) color = '#10b981';
            else if (targetValue >= 50) color = '#3b82f6';
            else if (targetValue >= 35) color = '#f59e0b';
            else color = '#ef4444';

            circle.style.background = `conic-gradient(${color} ${angle}deg, var(--gauge-bg) ${angle}deg)`;
        });
    }
});
