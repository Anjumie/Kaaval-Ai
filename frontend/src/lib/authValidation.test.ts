import assert from "node:assert/strict";
import test from "node:test";
import { validateIdentifier, validateLoginForm, validateOtp } from "./authValidation";

test("rejects personal email providers", () => {
  for (const email of ["officer@gmail.com", "si@yahoo.in", "admin@outlook.com"]) {
    const res = validateIdentifier(email);
    assert.equal(res.valid, false);
    assert.match(res.error ?? "", /Personal email providers are not permitted/);
  }
});

test("accepts valid official email formats and officer IDs", () => {
  const emailRes = validateIdentifier("  IO.Cyber@keralapolice.gov.in ");
  assert.equal(emailRes.valid, true);
  assert.equal(emailRes.kind, "email");
  assert.equal(emailRes.normalized, "io.cyber@keralapolice.gov.in");

  const idRes = validateIdentifier("kp-cyb-1042");
  assert.equal(idRes.valid, true);
  assert.equal(idRes.kind, "officer_id");
  assert.equal(idRes.normalized, "KP-CYB-1042");
});

test("enforces 6-digit numeric OTP and required password", () => {
  assert.notEqual(validateOtp("12345"), null);
  assert.notEqual(validateOtp("12ab56"), null);
  assert.equal(validateOtp("123456"), null);

  const invalid = validateLoginForm({
    identifier: "io.cyber@keralapolice.gov.in",
    password: "",
    otp: "123456",
  });
  assert.equal(invalid.isValid, false);

  const valid = validateLoginForm({
    identifier: "KP-CYB-1042",
    password: "sample-password-value",
    otp: "654321",
  });
  assert.equal(valid.isValid, true);
});
