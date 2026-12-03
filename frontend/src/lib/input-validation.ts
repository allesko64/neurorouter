/** Shared query limits for the demo input and send path. */
export const MAX_QUERY_LENGTH = 4000;
export const MIN_QUERY_LENGTH = 2;

const CONTROL_CHARS = /[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F]/;
const SPAM_REPEAT = /(.)\1{80,}/;

export type QueryValidation =
  | { ok: true; value: string }
  | { ok: false; error: string };

export function validateQuery(raw: string): QueryValidation {
  if (raw.length > MAX_QUERY_LENGTH) {
    return {
      ok: false,
      error: `Keep requests under ${MAX_QUERY_LENGTH.toLocaleString()} characters.`,
    };
  }

  if (CONTROL_CHARS.test(raw)) {
    return {
      ok: false,
      error: "Remove invalid control characters from your request.",
    };
  }

  const value = raw.trim();
  if (!value) {
    return { ok: false, error: "Enter a question before routing." };
  }

  if (value.length < MIN_QUERY_LENGTH) {
    return {
      ok: false,
      error: `Type at least ${MIN_QUERY_LENGTH} characters.`,
    };
  }

  if (SPAM_REPEAT.test(value)) {
    return {
      ok: false,
      error: "That looks like spam. Shorten or rephrase your request.",
    };
  }

  return { ok: true, value };
}
