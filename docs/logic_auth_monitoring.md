# Implementation Logic: Authentication & Monitoring

This document details the step-by-step logic for user interactions related to Authentication and System Monitoring in the IMS-TAS application.

## 1. Authentication Flow

### Sign Up (`/signup/`)
*   **Trigger**: User submits the registration form.
*   **Frontend**: Native HTML form validation.
*   **Backend Routing**: `core.urls` -> `SignUpView.as_view()` (Class-based CreateView).
*   **Backend Logic**: Django's built-in `UserCreationForm` handles password hashing and user creation.
*   **Response**: On success, redirects to the login page (`/login/`).

### Login / Logout (`/accounts/login/`, `/accounts/logout/`)
*   **Trigger**: User submits credentials or clicks logout.
*   **Backend Logic**: Handled entirely by Django's built-in `django.contrib.auth.urls`. Session cookies are established or destroyed.

### Password Reset Flow
**Step 1: Request Reset (`/forgot-password/`)**
*   **Trigger**: User submits email.
*   **Backend Logic (`ForgotPasswordView`)**: Checks if `User` exists. Generates a 6-digit OTP using `generate_otp()`. Saves it to the `PasswordResetOTP` model and emails the user (`send_mail()`). Stores the email in the current session.
*   **Response**: Redirects to `/verify-otp/`.

**Step 2: Verify OTP (`/verify-otp/`)**
*   **Trigger**: User submits the 6-digit OTP.
*   **Backend Logic (`VerifyOTPView`)**: Retrieves email from the session. Fetches the latest OTP from `PasswordResetOTP`. Validates the code and ensures it hasn't expired. If valid, sets `'reset_allowed': True` in session.
*   **Response**: Redirects to `/reset-password/`.

**Step 3: Set New Password (`/reset-password/`)**
*   **Trigger**: User submits the new password twice.
*   **Backend Logic (`ResetPasswordView`)**: Validates session flags. Uses `user.set_password()` to securely hash and update the password. Clears session flags.
*   **Response**: Redirects to login with a success message.

---

## 2. Telemetry & Monitoring

### Dashboard & Pods View (`/`, `/pods/`)
*   **Trigger**: User navigates to Home or the dedicated Pods page.
*   **Backend Logic (`home`, `pods_view`)**: 
    1.  Calls `fetch_tas_pods_data()`.
    2.  Executes multiple `subprocess.run` calls to `kubectl`:
        *   `kubectl get pods -n tas ...` (Status, Restarts, IPs)
        *   `kubectl top pods -n tas ...` (CPU/Memory metrics)
        *   `kubectl get nodes` (Node status)
    3.  Parses the raw text output into structured dictionaries. Calculates percentage usage based on hardcoded limits for the UI gauges.
    4.  Aggregates counts (Total, Running, Failed).
    5.  *Fallback*: Generates mock data if `kubectl` returns nothing (e.g., local dev without K8s).
*   **Response**: HTML template rendering `core/home.html` or `core/pods.html`.

### Async Pod Stats Refresh (`/api/stats/`)
*   **Trigger**: Frontend JavaScript polling (or manual refresh button).
*   **Backend Logic (`get_pod_stats_api`)**: Calls the same `fetch_tas_pods_data()` as above.
*   **Response**: Returns the pod data array as a JSON response.

### Node Monitor (`/node-monitor/`)
*   **Trigger**: User navigates to the Node Monitor page.
*   **Backend Logic (`node_monitor`)**: Executes `kubectl get nodes -A -o wide` via subprocess.
*   **Response**: Passes the raw stdout string to the `core/node_monitor.html` template for display within a `<pre>` block.
