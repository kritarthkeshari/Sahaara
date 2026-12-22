// Small wrapper around fetch for the CareBridge API.
// Until Firebase login is added, the user is identified by a phone number kept
// in localStorage and sent as X-Dev-User (accepted only by a local dev server).

const PHONE_KEY = "carebridge.devPhone";

export function getDevPhone(): string | null {
  return localStorage.getItem(PHONE_KEY);
}

export function setDevPhone(phone: string | null): void {
  if (phone) localStorage.setItem(PHONE_KEY, phone);
  else localStorage.removeItem(PHONE_KEY);
}

export class ApiError extends Error {
  constructor(
    public status: number,
    public detail: string,
  ) {
    super(detail);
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

function authHeaders(): Record<string, string> {
  const phone = getDevPhone();
  return phone ? { "X-Dev-User": phone } : {};
}

type Options = { method?: string; json?: unknown; form?: FormData };

export async function api<T>(path: string, options: Options = {}): Promise<T> {
  const headers = authHeaders();
  let body: BodyInit | undefined;
  if (options.json !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(options.json);
  } else if (options.form) {
    body = options.form; // the browser sets the multipart boundary itself
  }
  const res = await fetch(`/api/v1${path}`, {
    method: options.method ?? (body ? "POST" : "GET"),
    headers,
    body,
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      detail = formatDetail((await res.json()).detail);
    } catch {
      // not JSON: keep the status text
    }
    throw new ApiError(res.status, detail);
  }
  if (res.status === 204) return undefined as T; // deleted: there is no body
  return res.json() as Promise<T>;
}

// Images need the login header too, so fetch them and make a local URL.
export async function apiImageUrl(path: string): Promise<string> {
  const res = await fetch(`/api/v1${path}`, { headers: authHeaders() });
  if (!res.ok) throw new ApiError(res.status, "Couldn't load the photo");
  return URL.createObjectURL(await res.blob());
}
