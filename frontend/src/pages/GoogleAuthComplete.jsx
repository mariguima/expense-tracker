import { useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { getProfile } from "../api/authApi.js";
import { clearLegacySession } from "../api/authSession.js";
import { saveAccountProfile } from "../data/profileSettings.js";

export default function GoogleAuthComplete() {
  const navigate = useNavigate();

  useEffect(() => {
    let active = true;
    clearLegacySession();
    getProfile().then((data) => {
      if (!active) return;
      saveAccountProfile(data.user, data.financial_settings);
      navigate("/dashboard", { replace: true });
    }).catch(() => {
      if (active) navigate("/login?google_error=failed", { replace: true });
    });
    return () => { active = false; };
  }, [navigate]);

  return <div className="route-status" role="status">Finishing Google sign-in…</div>;
}
