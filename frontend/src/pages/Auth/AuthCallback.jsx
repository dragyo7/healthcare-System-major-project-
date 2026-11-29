import React, { useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { AlertCircle, CheckCircle2, Loader2 } from "lucide-react";
import { supabase, consumeOAuthIntent } from "../../lib/supabase";
import { authApi } from "../../api/authApi";
import { useAuth } from "../../contexts/AuthContext";

export default function AuthCallback() {
  const location = useLocation();
  const navigate = useNavigate();
  const { signInWithSupabaseGoogle, activateWithGoogle } = useAuth();
  const handledRef = useRef(false);

  const [status, setStatus] = useState("processing");
  const [message, setMessage] = useState("Verifying Google sign-in session...");
  const [returnPath, setReturnPath] = useState("/login");

  useEffect(() => {
    if (handledRef.current) return;
    handledRef.current = true;

    const processCallback = async () => {
      const intent = consumeOAuthIntent();
      if (intent.mode === "link") {
        setReturnPath("/patient/profile");
      } else if (intent.mode === "activate") {
        setReturnPath("/activate");
      }

      const params = new URLSearchParams(location.search);
      const oauthError = params.get("error");
      const oauthErrorDesc = params.get("error_description");
      const code = params.get("code");

      if (oauthError) {
        try {
          await supabase.auth.signOut({ scope: "local" });
        } catch (_) {}
        setStatus("error");
        setMessage(oauthErrorDesc || `Google authentication was cancelled or rejected (${oauthError}).`);
        return;
      }

      try {
        let sessionData = await supabase.auth.getSession();
        let session = sessionData?.data?.session || null;

        if (!session && code) {
          const exchanged = await supabase.auth.exchangeCodeForSession(code);
          if (exchanged?.error) {
            throw new Error(exchanged.error.message || "OAuth code exchange failed.");
          }
          session = exchanged?.data?.session || null;
        }

        if (!session?.access_token) {
          throw new Error("Missing or expired OAuth callback session. Please start Google sign-in again from the same origin.");
        }

        if (intent.mode === "activate") {
          if (!intent.activationToken) {
            throw new Error("Activation invitation token was not found in this browser session. Re-open your activation link and try again.");
          }
          await activateWithGoogle(intent.activationToken, session.access_token);
          setStatus("success");
          setMessage("Account activated and linked with Google. Redirecting to Patient Portal...");
          setTimeout(() => navigate("/patient", { replace: true }), 500);
          return;
        }

        if (intent.mode === "link") {
          await authApi.linkSupabaseGoogle(session.access_token);
          try {
            await supabase.auth.signOut({ scope: "local" });
          } catch (_) {}
          setStatus("success");
          setMessage("Google account linked to your patient profile. Redirecting...");
          setTimeout(() => navigate("/patient/profile?google_linked=true", { replace: true }), 500);
          return;
        }

        await signInWithSupabaseGoogle(session.access_token);
        setStatus("success");
        setMessage("Google sign-in verified. Redirecting to Patient Portal...");
        setTimeout(() => navigate("/patient", { replace: true }), 400);
      } catch (err) {
        try {
          await supabase.auth.signOut({ scope: "local" });
        } catch (_) {}
        setStatus("error");
        setMessage(err?.message || "Unable to complete Google sign-in.");
      }
    };

    processCallback();
  }, [location.search, navigate, signInWithSupabaseGoogle, activateWithGoogle]);

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-950 flex items-center justify-center p-4 text-slate-800 dark:text-slate-100">
      <div className="max-w-md w-full rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-xl text-center space-y-4">
        {status === "processing" && (
          <>
            <Loader2 className="h-8 w-8 animate-spin text-emerald-600 mx-auto" />
            <h1 className="text-lg font-bold">Completing Secure Sign-In</h1>
            <p className="text-xs text-slate-500 dark:text-slate-400">{message}</p>
          </>
        )}

        {status === "success" && (
          <>
            <CheckCircle2 className="h-8 w-8 text-emerald-600 mx-auto" />
            <h1 className="text-lg font-bold">Verification Complete</h1>
            <p className="text-xs text-emerald-700 dark:text-emerald-400">{message}</p>
          </>
        )}

        {status === "error" && (
          <>
            <AlertCircle className="h-8 w-8 text-rose-600 mx-auto" />
            <h1 className="text-lg font-bold">Google Sign-In Rejected</h1>
            <p className="text-xs text-rose-700 dark:text-rose-300 leading-relaxed">{message}</p>
            <div className="pt-2 flex flex-col gap-2">
              <Link
                to={returnPath}
                className="w-full py-2.5 px-4 rounded-xl bg-emerald-700 hover:bg-emerald-800 text-white text-xs font-bold transition-colors"
              >
                Return to Portal
              </Link>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
