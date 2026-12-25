// Every request to the CareBridge API goes through here, so these things are the same
// everywhere: who is asking, how long to wait for an answer, what to say when it fails, and
// the key that keeps an action sent twice from being done twice.
//
// Until Firebase login is added, the user is identified by a phone number kept in
// localStorage and sent as X-Dev-User (accepted only by a local dev server).

const PHONE_KEY = "carebridge.devPhone";

export function getDevPhone(): string | null {
  return localStorage.getItem(PHONE_KEY);
}

export function setDevPhone(phone: string | null): void {
  if (phone) localStorage.setItem(PHONE_KEY, phone);
  else localStorage.removeItem(PHONE_KEY);
}

// --- Errors ---

export const UNREACHABLE = "Can't reach CareBridge. Check your connection.";
export const TOO_SLOW = "CareBridge is taking too long to answer. Please try again.";

export class ApiError extends Error {
  constructor(
    public status: number, // 0: no answer came
    public detail: string,
    options?: ErrorOptions,
  ) {
    super(detail, options);
  }

  // The API understood the request and said no, and why. Anything else is a fault: no
  // connection, or an error on our side. Then the same request may work a moment later.
  get refused(): boolean {
    return this.status >= 400 && this.status < 500;
  }
}

// FastAPI returns validation errors as a list; turn them into one readable line.
export function formatDetail(detail: unknown): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((d) => String(d?.msg ?? d).replace(/^Value error, /, ""))
      .join(" · ");
  }
  return "Something went wrong";
}

async function errorFrom(res: Response): Promise<ApiError> {
  let detail = res.statusText || "Something went wrong";
  try {
    detail = formatDetail((await res.json()).detail);
  } catch {
    // Not JSON, so not from our API but from something in front of it: keep the status text.
  }
  // With the reference, a screenshot is enough to find the error in the logs
  // (backend/app/request_log.py).
  const reference = res.status >= 500 && res.headers.get("X-Request-ID");
  return new ApiError(res.status, reference ? `${detail} (reference ${reference})` : detail);
}

// The same for the parent's screens: Hindi first, like everything there.
export function errorForParent(e: unknown): string {
  if (e instanceof ApiError && e.refused) return e.detail;
  if (e instanceof ApiError && e.status === 0) {
    return "CareBridge से जुड़ नहीं पाए, इंटरनेट देख लें · Can't reach CareBridge, check the internet";
  }
  return "कुछ गड़बड़ हुई · Something went wrong";
}

// --- One request ---

function authHeaders(): Record<string, string> {
  const phone = getDevPhone();
  return phone ? { "X-Dev-User": phone } : {};
}

// Without a limit a page on a bad connection would wait, and say nothing, for minutes.
async function request<T>(path: string, init: RequestInit, seconds: number,
                          read: (res: Response) => Promise<T>): Promise<T> {
  const controller = new AbortController(); // older phones don't have AbortSignal.timeout()
  let late = false;
  const timer = setTimeout(() => {
    late = true;
    controller.abort();
  }, seconds * 1000);
  try {
    const res = await fetch(`/api/v1${path}`, { ...init, signal: controller.signal });
    if (!res.ok) throw await errorFrom(res);
    return await read(res);
  } catch (e) {
    if (e instanceof ApiError) throw e;
    throw new ApiError(0, late ? TOO_SLOW : UNREACHABLE, { cause: e });
  } finally {
    clearTimeout(timer);
  }
}

// --- The key of an action ---

// An action that got no answer may still have been done: the connection can break on the way
// back. So every action is sent with a key, and when the same one is sent again, it has the
// same key. The API then knows it, and doesn't do it a second time
// (backend/app/api/idempotency.py).
type Key = { value: string; since: number };
const unanswered = new Map<string, Key>();

// After this long, the same action is meant as a new one, such as the next refill of 10.
const KEY_LASTS_MS = 10 * 60_000;

function keyFor(action: string): string {
  const known = unanswered.get(action);
  if (known && Date.now() - known.since < KEY_LASTS_MS) return known.value;
  const bytes = crypto.getRandomValues(new Uint8Array(16)); // randomUUID() needs a newer phone
  const value = Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
  unanswered.set(action, { value, since: Date.now() });
  return value;
}

// What a form holds, as text, so that the same file chosen again is recognised.
function describe(form: FormData): string {
  return [...form].map(([name, value]) => (value instanceof File
    ? `${name}=${value.name} ${value.size} ${value.lastModified}`
    : `${name}=${value}`)).join("&");
}

// --- For the pages ---

type Options = {
  method?: string;
  json?: unknown;
  form?: FormData;
  seconds?: number; // how long to wait for the answer
};

export async function api<T>(path: string, options: Options = {}): Promise<T> {
  const headers = authHeaders();
  let body: BodyInit | undefined;
  if (options.json !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(options.json);
  } else if (options.form) {
    body = options.form; // the browser sets the multipart boundary itself
  }
  const method = options.method ?? (body ? "POST" : "GET");
  const seconds = options.seconds ?? (options.form ? 120 : 20); // a photo takes a while to send

  // Only a POST needs a key. PUT and DELETE end the same way however often they are sent.
  const action = method === "POST" && `${path} ${options.form ? describe(options.form) : body ?? ""}`;
  if (action) headers["Idempotency-Key"] = keyFor(action);
  try {
    const answer = await request(path, { method, headers, body }, seconds,
      async (res) => (res.status === 204 ? undefined : res.json()) as T); // 204: there is no body
    if (action) unanswered.delete(action); // done, so the next one like it is a new one
    return answer;
  } catch (e) {
    if (action && e instanceof ApiError && e.refused) unanswered.delete(action);
    throw e;
  }
}

// Images need the login header too, so fetch them and make a local URL.
export function apiImageUrl(path: string): Promise<string> {
  return request(path, { headers: authHeaders() }, 60,
    async (res) => URL.createObjectURL(await res.blob()));
}
