/**
 * SSE client wrapper (browser) — FE1.5.
 *
 * Wraps `EventSource` against the FE1.2 stream (`GET /api/v1/signals/stream`, which emits
 * named `signal` events with an `id:` for `Last-Event-ID` reconnect). Adds:
 *   • exponential backoff reconnect (native EventSource reconnects on a fixed interval; we
 *     close on error and reconnect with growing/​capped backoff, resetting on a clean open),
 *   • a connection-status callback (connecting / open / reconnecting / closed) for a
 *     NON-BLOCKING degraded state — existing signals stay on screen while reconnecting,
 *   • best-effort `Last-Event-ID` continuity across manual reconnects (passed as a query
 *     param so a future backend resume can honour it; harmless if ignored).
 *
 * The browser sends the httpOnly `op_session` cookie automatically (same-origin,
 * `withCredentials`); NO token is read or attached in client code (B-SEC-1). The default
 * stream path is same-origin relative, so the reverse proxy fronting Next + FastAPI carries
 * the cookie first-party — there is no backend URL or secret in the client bundle.
 *
 * `EventSource` and the timer functions are INJECTABLE so the wrapper is unit-testable in
 * node (vitest) without a DOM; the module references no browser global at import time.
 */

export type StreamStatus = "connecting" | "open" | "reconnecting" | "closed";

/** Same-origin relative path; a reverse proxy forwards `/api/*` to FastAPI (carries cookie). */
export const DEFAULT_STREAM_PATH = "/api/v1/signals/stream";

/** Minimal `EventSource` surface this wrapper needs (real DOM type is a superset). */
interface EventSourceLike {
  addEventListener(type: string, listener: (ev: MessageLike) => void): void;
  close(): void;
}
interface MessageLike {
  data?: string;
  lastEventId?: string;
}
type EventSourceCtor = new (
  url: string,
  init?: { withCredentials?: boolean },
) => EventSourceLike;

export interface OpenStreamOptions {
  url?: string;
  withCredentials?: boolean;
  onSignal: (data: unknown) => void;
  onStatus?: (status: StreamStatus) => void;
  // Injectables (default to the browser globals when present).
  EventSourceCtor?: EventSourceCtor;
  setTimeoutImpl?: (cb: () => void, ms: number) => unknown;
  clearTimeoutImpl?: (handle: unknown) => void;
  backoff?: { baseMs?: number; factor?: number; capMs?: number };
}

export interface SignalStreamHandle {
  close(): void;
}

/** Exponential backoff with a hard cap. `attempt` is 0-based. Pure → unit-tested. */
export function backoffDelay(
  attempt: number,
  baseMs = 1000,
  factor = 2,
  capMs = 30000,
): number {
  const delay = baseMs * Math.pow(factor, Math.max(0, attempt));
  return Math.min(delay, capMs);
}

/**
 * Open a resilient signal stream. Returns a handle whose `close()` stops all reconnects.
 * Call only in the browser (inside `useEffect`); never during SSR.
 */
export function openSignalStream(opts: OpenStreamOptions): SignalStreamHandle {
  const url = opts.url ?? DEFAULT_STREAM_PATH;
  const Ctor =
    opts.EventSourceCtor ??
    (globalThis as unknown as { EventSource?: EventSourceCtor }).EventSource;
  const setT =
    opts.setTimeoutImpl ?? ((cb: () => void, ms: number) => setTimeout(cb, ms));
  const clearT =
    opts.clearTimeoutImpl ?? ((handle: unknown) => clearTimeout(handle as never));
  const baseMs = opts.backoff?.baseMs ?? 1000;
  const factor = opts.backoff?.factor ?? 2;
  const capMs = opts.backoff?.capMs ?? 30000;

  if (!Ctor) {
    // No EventSource available (e.g. SSR or an old browser) — report closed, no-op handle.
    opts.onStatus?.("closed");
    return { close() {} };
  }

  let es: EventSourceLike | null = null;
  let attempt = 0;
  let lastEventId: string | undefined;
  let closed = false;
  let timer: unknown = null;

  const setStatus = (s: StreamStatus) => opts.onStatus?.(s);

  const connect = (): void => {
    if (closed) return;
    setStatus(attempt === 0 ? "connecting" : "reconnecting");
    const sep = url.includes("?") ? "&" : "?";
    const full = lastEventId
      ? `${url}${sep}lastEventId=${encodeURIComponent(lastEventId)}`
      : url;
    es = new Ctor(full, { withCredentials: opts.withCredentials ?? true });

    es.addEventListener("open", () => {
      attempt = 0; // a clean connection resets the backoff
      setStatus("open");
    });

    es.addEventListener("signal", (ev: MessageLike) => {
      if (ev.lastEventId) lastEventId = ev.lastEventId;
      if (typeof ev.data !== "string") return;
      try {
        opts.onSignal(JSON.parse(ev.data));
      } catch {
        /* ignore a malformed frame — keep the stream alive */
      }
    });

    es.addEventListener("error", () => {
      if (closed) return;
      es?.close();
      es = null;
      setStatus("reconnecting"); // non-blocking: existing signals remain rendered
      const delay = backoffDelay(attempt, baseMs, factor, capMs);
      attempt += 1;
      timer = setT(connect, delay);
    });
  };

  connect();

  return {
    close() {
      closed = true;
      if (timer != null) clearT(timer);
      es?.close();
      es = null;
      setStatus("closed");
    },
  };
}
