"use client";

import { useRouter } from "next/navigation";
import { FormEvent, useEffect, useId, useState } from "react";
import { ForensicsIllustration } from "@/components/ForensicsIllustration";
import { KaavalBrandMark } from "@/components/KaavalBrandMark";
import { OtpInput } from "@/components/OtpInput";
import { ApiError } from "@/lib/api";
import { getToken, isTokenValid, setToken } from "@/lib/auth";
import {
  GENERIC_AUTH_ERROR,
  loginWithCredentials,
  verifyMfaOtp,
} from "@/lib/authService";
import { validateIdentifier, validateLoginForm } from "@/lib/authValidation";

const FEATURE_HIGHLIGHTS = [
  {
    title: "Evidence Integrity",
    description: "Secure evidence handling and cryptographic verification.",
    icon: "shield",
  },
  {
    title: "Intelligent Analysis",
    description: "AI-assisted communication analysis and grooming-stage indicators.",
    icon: "scan",
  },
  {
    title: "Investigation Intelligence",
    description: "Timeline reconstruction, entity relationships and forensic reporting.",
    icon: "graph",
  },
] as const;

function FeatureIcon({ kind }: { kind: "shield" | "scan" | "graph" }) {
  if (kind === "shield") {
    return (
      <svg viewBox="0 0 20 20" fill="none" className="h-4 w-4 text-[#16B8A6]" aria-hidden="true">
        <path
          d="M10 2.5L4 5V9.6C4 13.7 6.6 17.3 10 18.4C13.4 17.3 16 13.7 16 9.6V5L10 2.5Z"
          stroke="currentColor"
          strokeWidth="1.6"
        />
        <path
          d="M7.5 10.2L9.2 11.9L12.7 8.4"
          stroke="currentColor"
          strokeWidth="1.6"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
    );
  }
  if (kind === "scan") {
    return (
      <svg viewBox="0 0 20 20" fill="none" className="h-4 w-4 text-[#16B8A6]" aria-hidden="true">
        <path
          d="M3 7V4.5A1.5 1.5 0 0 1 4.5 3H7M13 3H15.5A1.5 1.5 0 0 1 17 4.5V7M17 13V15.5A1.5 1.5 0 0 1 15.5 17H13M7 17H4.5A1.5 1.5 0 0 1 3 15.5V13"
          stroke="currentColor"
          strokeWidth="1.6"
          strokeLinecap="round"
        />
        <path d="M6 10H14" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
      </svg>
    );
  }
  return (
    <svg viewBox="0 0 20 20" fill="none" className="h-4 w-4 text-[#16B8A6]" aria-hidden="true">
      <circle cx="5" cy="14" r="2" stroke="currentColor" strokeWidth="1.5" />
      <circle cx="10" cy="6" r="2" stroke="currentColor" strokeWidth="1.5" />
      <circle cx="15" cy="13" r="2" stroke="currentColor" strokeWidth="1.5" />
      <path
        d="M6.2 12.4L8.8 7.6M11.3 7.5L13.7 11.4"
        stroke="currentColor"
        strokeWidth="1.5"
        strokeLinecap="round"
      />
    </svg>
  );
}

export default function LoginPage() {
  const router = useRouter();
  const baseId = useId();

  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [otp, setOtp] = useState("");
  const [showPassword, setShowPassword] = useState(false);

  const [touched, setTouched] = useState({
    identifier: false,
    password: false,
    otp: false,
  });
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);

  useEffect(() => {
    if (isTokenValid(getToken())) {
      router.replace("/cases");
    }
  }, [router]);

  const formCheck = validateLoginForm({ identifier, password, otp });
  const idPreview = validateIdentifier(identifier);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setTouched({ identifier: true, password: true, otp: true });
    setSubmitError(null);

    if (!formCheck.isValid) {
      return;
    }

    setSubmitting(true);

    try {
      const normalizedId = idPreview.normalized;
      const idKind = idPreview.kind ?? "email";

      const loginResult = await loginWithCredentials({
        identifier: normalizedId,
        identifierKind: idKind,
        password,
      });

      let accessToken: string | undefined;
      if (loginResult.status === "mfa_required") {
        const verified = await verifyMfaOtp({
          challengeToken: loginResult.mfaChallengeToken,
          identifier: normalizedId,
          otp: otp.trim(),
        });
        accessToken = verified.access_token;
      } else {
        accessToken = loginResult.accessToken;
      }

      if (!accessToken) {
        setSubmitError(GENERIC_AUTH_ERROR);
        return;
      }

      setToken(accessToken);
      setPassword("");
      setOtp("");
      router.replace("/cases");
    } catch (err) {
      if (err instanceof ApiError) {
        setSubmitError(err.message);
      } else {
        setSubmitError(GENERIC_AUTH_ERROR);
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="min-h-screen bg-[#071426] lg:grid lg:grid-cols-12">
      {/* LEFT PANEL — Product introduction */}
      <aside className="relative flex flex-col justify-between bg-gradient-to-b from-[#071426] via-[#0B1D33] to-[#071426] px-6 py-8 text-[#F5F8FC] sm:px-10 lg:col-span-6 lg:px-12 lg:py-10 xl:col-span-7">
        <div className="mx-auto flex w-full max-w-xl flex-1 flex-col justify-between gap-8">
          {/* Header & custom shield mark */}
          <div className="space-y-6">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-3.5">
                <KaavalBrandMark className="h-11 w-11 shrink-0" />
                <div>
                  <span className="block text-lg font-bold tracking-wider text-[#F5F8FC]">
                    KAAVAL AI
                  </span>
                  <span className="block text-xs font-medium text-[#8FA3B8]">
                    Cyber Investigation &amp; Digital Evidence Intelligence
                  </span>
                </div>
              </div>
              <span className="inline-flex items-center rounded-full border border-[#123454] bg-[#0B1D33] px-3 py-1 text-[11px] font-medium text-[#8FA3B8]">
                Prototype / Demonstration Environment
              </span>
            </div>

            <div className="space-y-3 pt-2">
              <p className="text-xs font-semibold tracking-widest text-[#16B8A6] uppercase">
                AI-Assisted Cyber Investigation &amp; Digital Evidence Analysis
              </p>
              <h1 className="text-2xl leading-tight font-bold tracking-tight text-[#F5F8FC] sm:text-3xl lg:text-[2rem]">
                Protecting the Digital World. Supporting Every Investigation.
              </h1>
              <p className="text-sm leading-relaxed text-[#8FA3B8]">
                An intelligent digital forensics platform designed to assist authorised
                investigation personnel in analysing digital evidence, identifying online
                grooming indicators and reconstructing communication timelines.
              </p>
            </div>

            {/* Three compact feature highlights */}
            <ul className="space-y-3 pt-1">
              {FEATURE_HIGHLIGHTS.map((item) => (
                <li
                  key={item.title}
                  className="flex items-start gap-3 rounded-lg border border-[#123454] bg-[#0B1D33]/65 px-3.5 py-2.5"
                >
                  <span className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-md border border-[#123454] bg-[#071426]">
                    <FeatureIcon kind={item.icon} />
                  </span>
                  <div>
                    <h2 className="text-sm font-semibold text-[#F5F8FC]">
                      {item.title}
                    </h2>
                    <p className="text-xs leading-relaxed text-[#8FA3B8]">
                      {item.description}
                    </p>
                  </div>
                </li>
              ))}
            </ul>
          </div>

          {/* Subtle digital forensics illustration */}
          <div className="space-y-3">
            <ForensicsIllustration />
            <p className="text-[11px] text-[#8FA3B8]">
              Intended operational context: Cyber Cell / Cyber Crime Police Station
              investigation workflow prototype. Not an officially deployed police system.
            </p>
          </div>
        </div>
      </aside>

      {/* RIGHT PANEL — Secure officer login */}
      <main className="flex flex-col justify-between bg-[#F5F8FC] px-6 py-8 sm:px-10 lg:col-span-6 lg:px-12 lg:py-10 xl:col-span-5">
        <div className="mx-auto flex w-full max-w-md flex-1 flex-col justify-center">
          <div className="rounded-2xl border border-slate-200/90 bg-white p-6 shadow-sm sm:p-8">
            <div className="mb-5 flex items-center justify-between gap-2">
              <span className="inline-flex items-center gap-1.5 rounded-md border border-[#16B8A6]/30 bg-[#16B8A6]/10 px-2.5 py-1 text-[11px] font-semibold text-[#0B1D33]">
                <span className="h-1.5 w-1.5 rounded-full bg-[#16B8A6]" aria-hidden="true" />
                Restricted Access Portal
              </span>
              <span className="text-[11px] font-medium text-slate-500">
                Prototype / Demonstration Environment
              </span>
            </div>

            <div className="mb-6">
              <h2 className="text-2xl font-bold tracking-tight text-[#071426]">
                Officer Sign In
              </h2>
              <p className="mt-1 text-sm text-slate-600">
                Restricted access for authorised investigation personnel.
              </p>
            </div>

            <form onSubmit={handleSubmit} noValidate className="space-y-4">
              {/* Field 1: Official Email Address / Officer ID */}
              <div>
                <label
                  htmlFor={`${baseId}-identifier`}
                  className="block text-sm font-semibold text-[#0B1D33]"
                >
                  Official Email Address / Officer ID
                </label>
                <input
                  id={`${baseId}-identifier`}
                  name="identifier"
                  type="text"
                  required
                  autoComplete="username"
                  value={identifier}
                  onChange={(e) => {
                    setIdentifier(e.target.value);
                    setSubmitError(null);
                  }}
                  onBlur={() => setTouched((t) => ({ ...t, identifier: true }))}
                  placeholder="Enter your registered official email or officer ID"
                  aria-invalid={touched.identifier && Boolean(formCheck.errors.identifier)}
                  aria-describedby={`${baseId}-identifier-help`}
                  className={`mt-1.5 block w-full rounded-lg border bg-white px-3.5 py-2.5 text-sm text-[#071426] placeholder:text-slate-400 transition focus:outline-none focus:ring-2 ${
                    touched.identifier && formCheck.errors.identifier
                      ? "border-rose-500 focus:border-rose-600 focus:ring-rose-200"
                      : "border-slate-300 focus:border-[#123454] focus:ring-[#16B8A6]/30"
                  }`}
                />
                {touched.identifier && formCheck.errors.identifier ? (
                  <p
                    id={`${baseId}-identifier-help`}
                    role="alert"
                    className="mt-1.5 text-xs font-medium text-rose-700"
                  >
                    {formCheck.errors.identifier}
                  </p>
                ) : (
                  <p id={`${baseId}-identifier-help`} className="mt-1.5 text-xs text-slate-500">
                    Verified by the server against administrator-provisioned officer records.
                  </p>
                )}
              </div>

              {/* Field 2: Password with show/hide toggle */}
              <div>
                <label
                  htmlFor={`${baseId}-password`}
                  className="block text-sm font-semibold text-[#0B1D33]"
                >
                  Password
                </label>
                <div className="relative mt-1.5">
                  <input
                    id={`${baseId}-password`}
                    name="password"
                    type={showPassword ? "text" : "password"}
                    required
                    autoComplete="current-password"
                    value={password}
                    onChange={(e) => {
                      setPassword(e.target.value);
                      setSubmitError(null);
                    }}
                    onBlur={() => setTouched((t) => ({ ...t, password: true }))}
                    placeholder="Enter your password"
                    aria-invalid={touched.password && Boolean(formCheck.errors.password)}
                    aria-describedby={
                      touched.password && formCheck.errors.password
                        ? `${baseId}-password-err`
                        : undefined
                    }
                    className={`block w-full rounded-lg border bg-white py-2.5 pr-16 pl-3.5 text-sm text-[#071426] placeholder:text-slate-400 transition focus:outline-none focus:ring-2 ${
                      touched.password && formCheck.errors.password
                        ? "border-rose-500 focus:border-rose-600 focus:ring-rose-200"
                        : "border-slate-300 focus:border-[#123454] focus:ring-[#16B8A6]/30"
                    }`}
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((prev) => !prev)}
                    aria-label={showPassword ? "Hide password" : "Show password"}
                    aria-pressed={showPassword}
                    className="absolute inset-y-1.5 right-1.5 flex items-center gap-1 rounded-md px-2 text-xs font-medium text-slate-600 hover:bg-slate-100 hover:text-[#071426] focus-visible:outline-2 focus-visible:outline-[#123454]"
                  >
                    {showPassword ? "Hide" : "Show"}
                  </button>
                </div>
                {touched.password && formCheck.errors.password && (
                  <p
                    id={`${baseId}-password-err`}
                    role="alert"
                    className="mt-1.5 text-xs font-medium text-rose-700"
                  >
                    {formCheck.errors.password}
                  </p>
                )}
              </div>

              {/* Field 3: Multi-Factor Authentication (MFA) 6-digit OTP */}
              <div className="rounded-xl border border-slate-200 bg-slate-50/80 p-3.5">
                <div className="mb-2 flex items-center justify-between gap-2">
                  <label
                    id={`${baseId}-otp-label`}
                    htmlFor={`${baseId}-otp`}
                    className="text-sm font-semibold text-[#0B1D33]"
                  >
                    Multi-Factor Authentication (MFA)
                  </label>
                  <span className="rounded bg-[#0B1D33] px-2 py-0.5 text-[10px] font-semibold tracking-wide text-[#16B8A6] uppercase">
                    Required
                  </span>
                </div>

                <OtpInput
                  id={`${baseId}-otp`}
                  value={otp}
                  onChange={(next) => {
                    setOtp(next);
                    setSubmitError(null);
                  }}
                  onBlur={() => setTouched((t) => ({ ...t, otp: true }))}
                  disabled={submitting}
                  hasError={touched.otp && Boolean(formCheck.errors.otp)}
                  describedBy={`${baseId}-otp-help`}
                />

                {touched.otp && formCheck.errors.otp ? (
                  <p
                    id={`${baseId}-otp-help`}
                    role="alert"
                    className="mt-2 text-xs font-medium text-rose-700"
                  >
                    {formCheck.errors.otp}
                  </p>
                ) : (
                  <p id={`${baseId}-otp-help`} className="mt-2 text-xs text-slate-600">
                    Enter the 6-digit TOTP code from your registered authenticator app.
                    Server-side OTP verification is enforced.
                  </p>
                )}
              </div>

              {submitError && (
                <div
                  role="alert"
                  className="rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs leading-relaxed font-medium text-rose-800"
                >
                  {submitError}
                </div>
              )}

              <button
                type="submit"
                disabled={!formCheck.isValid || submitting}
                className="flex w-full items-center justify-center gap-2 rounded-lg bg-[#0B1D33] px-4 py-2.5 text-sm font-semibold text-[#F5F8FC] shadow-xs transition hover:bg-[#123454] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#16B8A6] disabled:cursor-not-allowed disabled:bg-slate-300 disabled:text-slate-600"
              >
                {submitting && (
                  <span
                    className="h-4 w-4 animate-spin rounded-full border-2 border-[#16B8A6] border-t-transparent"
                    aria-hidden="true"
                  />
                )}
                {submitting ? "Verifying Credentials & MFA..." : "Secure Sign In"}
              </button>
            </form>

            <div className="mt-5 space-y-3 border-t border-slate-200 pt-4 text-xs text-slate-600">
              <p className="font-medium text-slate-700">
                Forgot password? Contact your department administrator.
              </p>
              <p className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 leading-relaxed text-slate-600">
                Access is provisioned by an authorised system administrator. Unregistered
                accounts cannot access this platform.
              </p>
            </div>
          </div>
        </div>

        {/* Security and privacy footer */}
        <footer className="mx-auto mt-6 w-full max-w-md space-y-1 text-center text-[11px] leading-relaxed text-slate-500">
          <p className="font-semibold text-slate-700">
            Restricted System | Access is monitored and audited
          </p>
          <p>
            Confidential investigation session notice · Evidence and audit logs are
            protected under institutional access controls.
          </p>
          <p>Prototype / Demonstration Environment · KAAVAL AI College Project</p>
        </footer>
      </main>
    </div>
  );
}
