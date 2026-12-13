"use client";

import { ClipboardEvent, KeyboardEvent, useRef } from "react";

interface OtpInputProps {
  id: string;
  value: string;
  onChange: (nextValue: string) => void;
  onBlur?: () => void;
  disabled?: boolean;
  hasError?: boolean;
  describedBy?: string;
}

export function OtpInput({
  id,
  value,
  onChange,
  onBlur,
  disabled = false,
  hasError = false,
  describedBy,
}: OtpInputProps) {
  const inputRefs = useRef<Array<HTMLInputElement | null>>([]);
  const digits = Array.from({ length: 6 }, (_, idx) => value[idx] ?? "");

  function focusBox(index: number) {
    const clamped = Math.max(0, Math.min(5, index));
    inputRefs.current[clamped]?.focus();
  }

  function updateDigit(index: number, char: string) {
    const clean = char.replace(/\D/g, "");
    if (!clean) {
      const next = digits.map((d, i) => (i === index ? "" : d)).join("");
      onChange(next);
      return;
    }

    if (clean.length > 1) {
      const merged = clean.slice(0, 6);
      onChange(merged);
      focusBox(Math.min(5, merged.length - 1));
      return;
    }

    const nextDigits = [...digits];
    nextDigits[index] = clean;
    onChange(nextDigits.join(""));
    if (index < 5) {
      focusBox(index + 1);
    }
  }

  function handleKeyDown(index: number, event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === "Backspace") {
      if (digits[index]) {
        const next = [...digits];
        next[index] = "";
        onChange(next.join(""));
      } else if (index > 0) {
        const next = [...digits];
        next[index - 1] = "";
        onChange(next.join(""));
        focusBox(index - 1);
      }
      event.preventDefault();
    } else if (event.key === "ArrowLeft" && index > 0) {
      focusBox(index - 1);
      event.preventDefault();
    } else if (event.key === "ArrowRight" && index < 5) {
      focusBox(index + 1);
      event.preventDefault();
    }
  }

  function handlePaste(event: ClipboardEvent<HTMLInputElement>) {
    const pasted = event.clipboardData.getData("text").replace(/\D/g, "").slice(0, 6);
    if (!pasted) return;
    event.preventDefault();
    onChange(pasted);
    focusBox(Math.min(5, pasted.length - 1));
  }

  return (
    <div
      role="group"
      aria-labelledby={`${id}-label`}
      aria-describedby={describedBy}
      className="grid grid-cols-6 gap-2"
    >
      {digits.map((digit, index) => (
        <input
          key={index}
          id={index === 0 ? id : `${id}-${index}`}
          ref={(el) => {
            inputRefs.current[index] = el;
          }}
          type="text"
          inputMode="numeric"
          pattern="[0-9]*"
          maxLength={1}
          autoComplete={index === 0 ? "one-time-code" : "off"}
          aria-label={`Authenticator OTP digit ${index + 1} of 6`}
          aria-invalid={hasError}
          disabled={disabled}
          value={digit}
          onChange={(e) => updateDigit(index, e.target.value)}
          onKeyDown={(e) => handleKeyDown(index, e)}
          onPaste={handlePaste}
          onBlur={index === 5 ? onBlur : undefined}
          className={`h-11 w-full rounded-lg border bg-white text-center font-mono text-base font-semibold text-[#071426] transition focus:outline-none focus:ring-2 ${
            hasError
              ? "border-rose-500 focus:border-rose-600 focus:ring-rose-200"
              : "border-slate-300 focus:border-[#123454] focus:ring-[#16B8A6]/30"
          } disabled:cursor-not-allowed disabled:bg-slate-100`}
        />
      ))}
    </div>
  );
}
