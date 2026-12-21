const USER_AGENT = 'poe2-mcp-server/1.0.0 (MCP; Claude Desktop integration)';

/** Longest time one web request may take (connect + body). */
const REQUEST_TIMEOUT_MS = 20_000;
/** Longest a call waits for a free request slot before giving up (instead of sleeping for minutes). */
const MAX_WAIT_MS = 8_000;
/** How long a JSON answer is reused (prices move slowly; saves the sites' request limits). */
const CACHE_TTL_MS = 10 * 60 * 1000;

/** The site's request limit is used up for now; the message says when to try again. */
class RateLimitError extends Error {
  constructor(message: string) {
    super(message);
    this.name = 'RateLimitError';
  }
}

/** A signal that aborts a fetch after REQUEST_TIMEOUT_MS. */
function timeoutSignal(ms: number = REQUEST_TIMEOUT_MS): AbortSignal {
  return AbortSignal.timeout(ms);
}

/** Simple rate limiter: max N requests per window (ms). */
class RateLimiter {
  private timestamps: number[] = [];
  constructor(
    private maxRequests: number,
    private windowMs: number,
  ) {}

  async wait(maxWaitMs: number = MAX_WAIT_MS): Promise<void> {
    const now = Date.now();
    this.timestamps = this.timestamps.filter((t) => now - t < this.windowMs);
    if (this.timestamps.length >= this.maxRequests) {
      const oldest = this.timestamps[0]!;
      const delay = this.windowMs - (now - oldest) + 50;
      if (delay > maxWaitMs) {
        throw new RateLimitError(
          `Request limit for this site reached; try again in about ${Math.ceil(delay / 1000)} s.`,
        );
      }
      await new Promise((r) => setTimeout(r, delay));
      this.timestamps = this.timestamps.filter((t) => Date.now() - t < this.windowMs);
    }
    this.timestamps.push(Date.now());
  }
}

const jsonCache = new Map<string, { t: number; data: unknown }>();

/** Turn an aborted fetch into a clear message. */
function describeFetchError(error: unknown, url: string): Error {
  if (error instanceof Error && (error.name === 'TimeoutError' || error.name === 'AbortError')) {
    return new Error(`No answer from ${new URL(url).host} within ${REQUEST_TIMEOUT_MS / 1000} s.`);
  }
  return error instanceof Error ? error : new Error(String(error));
}

/** Generic JSON fetch with error handling, a time limit and a short cache. */
async function fetchJson<T>(url: string, limiter?: RateLimiter): Promise<T> {
  const hit = jsonCache.get(url);
  if (hit && Date.now() - hit.t < CACHE_TTL_MS) return hit.data as T;
  if (limiter) await limiter.wait();
  try {
    const res = await fetch(url, {
      headers: {
        'User-Agent': USER_AGENT,
        Accept: 'application/json',
      },
      signal: timeoutSignal(),
    });
    if (!res.ok) {
      const body = await res.text().catch(() => '');
      throw new Error(`HTTP ${res.status} from ${url}: ${body.slice(0, 200)}`);
    }
    const type = res.headers.get('content-type') ?? '';
    if (!type.includes('json')) {
      throw new Error(`${new URL(url).host} answered with a web page instead of data (its API may have moved)`);
    }
    const data = (await res.json()) as T;
    jsonCache.set(url, { t: Date.now(), data });
    return data;
  } catch (error) {
    throw describeFetchError(error, url);
  }
}

export {
  USER_AGENT,
  RateLimiter,
  RateLimitError,
  fetchJson,
  timeoutSignal,
  describeFetchError,
  REQUEST_TIMEOUT_MS,
};
