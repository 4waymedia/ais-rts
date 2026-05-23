"use client";

import { useState } from "react";
import { Phone, KeyRound, Loader2, Activity } from "lucide-react";
import { useAuth, validatePhone } from "@/lib/auth";

export default function LoginPage() {
  const { login } = useAuth();
  const [phone, setPhone] = useState("");
  const [code, setCode] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [step, setStep] = useState<"phone" | "code">("phone");

  const handleSendCode = () => {
    if (!validatePhone(phone)) {
      setError("Enter a valid 10-11 digit phone number");
      return;
    }
    setError("");
    setStep("code");
  };

  const handleLogin = async () => {
    setLoading(true);
    setError("");
    const ok = await login(phone.replace(/\D/g, ""), code);
    if (!ok) {
      setError("Invalid verification code. Try 123456 for demo accounts.");
    }
    setLoading(false);
  };

  return (
    <div className="min-h-screen bg-slate-50 flex items-center justify-center p-4">
      <div className="w-full max-w-sm">
        <div className="text-center mb-8">
          <div className="inline-flex items-center justify-center w-12 h-12 bg-brand-600 rounded-xl mb-4">
            <Activity className="w-6 h-6 text-white" />
          </div>
          <h1 className="text-2xl font-bold text-slate-800">AIS-RTS</h1>
          <p className="text-sm text-slate-500 mt-1">Phone verification required</p>
        </div>

        <div className="bg-white rounded-xl shadow-sm border p-6 space-y-4">
          {step === "phone" ? (
            <>
              <div>
                <label className="block text-sm font-medium text-slate-700 mb-1">Phone Number</label>
                <div className="flex items-center gap-2 px-3 py-2.5 border rounded-lg focus-within:ring-2 focus-within:ring-brand-500">
                  <Phone className="w-4 h-4 text-slate-400" />
                  <input
                    type="tel"
                    value={phone}
                    onChange={(e) => setPhone(e.target.value)}
                    onKeyDown={(e) => e.key === "Enter" && handleSendCode()}
                    placeholder="(555) 555-5555"
                    className="flex-1 outline-none text-sm"
                  />
                </div>
                <p className="text-xs text-slate-400 mt-1">Demo: 15555555555 (Admin) or 15555555556 (User)</p>
              </div>
              {error && <p className="text-sm text-red-600">{error}</p>}
              <button
                onClick={handleSendCode}
                className="w-full py-2.5 bg-brand-600 text-white rounded-lg text-sm font-medium hover:bg-brand-700"
              >
                Send Verification Code
              </button>
            </>
          ) : (
            <>
              <div>
                <label className="block text-sm font-medium text-slate-700 mb-1">Verification Code</label>
                <div className="flex items-center gap-2 px-3 py-2.5 border rounded-lg focus-within:ring-2 focus-within:ring-brand-500">
                  <KeyRound className="w-4 h-4 text-slate-400" />
                  <input
                    type="text"
                    value={code}
                    onChange={(e) => setCode(e.target.value)}
                    onKeyDown={(e) => e.key === "Enter" && handleLogin()}
                    placeholder="123456"
                    maxLength={6}
                    className="flex-1 outline-none text-sm"
                  />
                </div>
                <p className="text-xs text-slate-400 mt-1">Demo code: 123456</p>
              </div>
              {error && <p className="text-sm text-red-600">{error}</p>}
              <button
                onClick={handleLogin}
                disabled={loading}
                className="w-full py-2.5 bg-brand-600 text-white rounded-lg text-sm font-medium hover:bg-brand-700 disabled:opacity-50 flex items-center justify-center gap-2"
              >
                {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : null}
                Verify & Sign In
              </button>
              <button
                onClick={() => { setStep("phone"); setError(""); }}
                className="w-full text-sm text-slate-500 hover:text-slate-700"
              >
                ← Back to phone entry
              </button>
            </>
          )}
        </div>
      </div>
    </div>
  );
}