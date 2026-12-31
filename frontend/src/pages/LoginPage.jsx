import { Link, useLocation, useNavigate } from "react-router-dom";
import AuthLayout from "../components/auth/AuthLayout.jsx";
import LoginForm from "../components/auth/LoginForm.jsx";
import { saveAccountProfile } from "../data/profileSettings.js";

export default function LoginPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const googleError = new URLSearchParams(location.search).get("google_error");
  const googleMessages = {
    unavailable: "Google sign-in is not configured yet. Use your email and password for now.",
    failed: "Google sign-in could not be completed. Please try again.",
    cancelled: "Google sign-in was cancelled.",
    expired: "Your sign-in expired. Please try again.",
    link_required: "This email already has an account. Sign in with your password, then connect Google in Account settings.",
  };

  return (
    <AuthLayout
      title={<>Good to see<br />you again</>}
      description="Sign in to pick up where you left off and keep your spending in view."
    >
      {location.state?.passwordReset && <p className="auth-success" role="status">Password updated. Sign in with your new password.</p>}
      {googleError && <p className="form-error auth-google-error" role="alert">{googleMessages[googleError] || googleMessages.failed}</p>}
      <a className="auth-google-button" href="/api/auth/google/start"><span className="auth-google-mark" aria-hidden="true">G</span>Continue with Google</a>
      <div className="auth-divider"><span>or sign in with email</span></div>
      <LoginForm onLoginSuccess={(data) => { saveAccountProfile(data.user, data.financial_settings); navigate("/dashboard"); }} />
      <p className="auth-switch auth-forgot"><Link to="/forgot-password">Forgot your password?</Link></p>
      <p className="auth-switch">New to Expense Tracker? <Link to="/signup">Create an account</Link></p>
    </AuthLayout>
  );
}
