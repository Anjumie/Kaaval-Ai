export const PERSONAL_EMAIL_DOMAINS = new Set<string>([
  "gmail.com",
  "googlemail.com",
  "yahoo.com",
  "yahoo.in",
  "yahoo.co.in",
  "yahoo.co.uk",
  "hotmail.com",
  "outlook.com",
  "live.com",
  "msn.com",
  "icloud.com",
  "me.com",
  "aol.com",
  "proton.me",
  "protonmail.com",
  "rediffmail.com",
  "yandex.com",
  "gmx.com",
  "mail.com",
]);

const EMAIL_SYNTAX_RE = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;
const OFFICER_ID_RE = /^[A-Za-z0-9][A-Za-z0-9/_-]{3,23}$/;
const OTP_RE = /^\d{6}$/;

export type IdentifierKind = "email" | "officer_id";

export interface IdentifierValidationResult {
  valid: boolean;
  kind: IdentifierKind | null;
  normalized: string;
  error: string | null;
}

export interface LoginFormErrors {
  identifier: string | null;
  password: string | null;
  otp: string | null;
}

const DEVELOPER_EMAIL=process.env.NEXT_PUBLIC_DEVELOPER_EMAIL?.trim().toLowerCase();
export function validateIdentifier(rawValue: string): IdentifierValidationResult {
  const trimmed = rawValue.trim();

  if (!trimmed) {
    return {
      valid: false,
      kind: null,
      normalized: "",
      error: "Official email address or Officer ID is required.",
    };
  }

  if (trimmed.includes("@")) {
    const normalized = trimmed.toLowerCase();

    if (!EMAIL_SYNTAX_RE.test(normalized)) {
      return {
        valid: false,
        kind: "email",
        normalized,
        error: "Enter a valid official email address.",
      };
    }

    const domain = normalized.split("@")[1] ?? "";

    if (
      PERSONAL_EMAIL_DOMAINS.has(domain) &&
      normalized !== DEVELOPER_EMAIL
    ) {
      return {
        valid: false,
        kind: "email",
        normalized,
        error:
          "Personal email providers are not permitted. Use an administrator-provisioned official email or Officer ID.",
      };
    }

    return {
      valid: true,
      kind: "email",
      normalized,
      error: null,
    };
  }

  if (!OFFICER_ID_RE.test(trimmed)) {
    return {
      valid: false,
      kind: "officer_id",
      normalized: trimmed.toUpperCase(),
      error:
        "Enter a valid department Officer ID (4–24 alphanumeric characters) or official email.",
    };
  }

  return {
    valid: true,
    kind: "officer_id",
    normalized: trimmed.toUpperCase(),
    error: null,
  };
}

export function validatePassword(value: string): string | null {
  if (!value || value.length === 0) {
    return "Password is required.";
  }
  return null;
}

export function validateOtp(rawValue: string): string | null {
  const cleaned = rawValue.trim();
  if (!cleaned) {
    return "A 6-digit authenticator OTP is required.";
  }
  if (!OTP_RE.test(cleaned)) {
    return "Enter the 6-digit numeric verification code from your authenticator app.";
  }
  return null;
}

export function validateLoginForm(values: {
  identifier: string;
  password: string;
  otp: string;
}): { isValid: boolean; errors: LoginFormErrors } {
  const idCheck = validateIdentifier(values.identifier);
  const passwordError = validatePassword(values.password);
  const otpError = validateOtp(values.otp);

  return {
    isValid: idCheck.valid && passwordError === null && otpError === null,
    errors: {
      identifier: idCheck.error,
      password: passwordError,
      otp: otpError,
    },
  };
}
