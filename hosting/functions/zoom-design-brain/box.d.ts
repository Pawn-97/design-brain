/**
 * AgentBox runtime globals injected into every edge function.
 *
 * `Box` is mounted on `globalThis` by the runtime bootstrap — no import
 * required. The shapes below mirror the real implementation in
 * `edge-runtime-main/box_bootstrap.ts`.
 */

/** Visitor identity decoded from the AgentBox auth JWT. */
interface BoxVisitorInfo {
  /** Stable user UUID issued by the auth service. */
  userId: string;
  /** Visitor email (may be empty if the IdP did not provide it). */
  email: string;
  /** Display name (may be empty if the IdP did not provide it). */
  name: string;
}

/**
 * Inputs to `Box.authn()`.
 *
 * Prefer the `cookie` / `queryString` callable form (framework-agnostic).
 * The legacy `request` form is kept for backward compatibility with code
 * written against earlier runtimes.
 *
 * Either shape may also carry `redirectUrl`, which is used to build the
 * login redirect URL returned when the visitor is not authenticated.
 */
type BoxAuthnOptions =
  | {
      /** Where to send the visitor after a successful login. Defaults to the current page. */
      redirectUrl?: string;
      /** Returns the raw `Cookie` header for the current request. */
      cookie?: () => string;
      /** Returns the raw query string (with or without leading `?`) for the current request. */
      queryString?: () => string;
    }
  | {
      /**
       * Current HTTP request — cookie and query string are read from it.
       *
       * @deprecated Pass `cookie` and optional `queryString` callables instead.
       */
      request?: Request;
      /** Where to send the visitor after a successful login. Defaults to the current page. */
      redirectUrl?: string;
    };

/**
 * Result of `Box.authn()`.
 *
 * - If `visitor` is non-null the caller is authenticated.
 * - Otherwise `redirectUrl` (when non-null) is the URL the caller should
 *   send the browser to in order to start the login flow. `redirectUrl`
 *   may be `null` if no auth service is configured for this function.
 */
interface BoxAuthnResult {
  visitor: BoxVisitorInfo | null;
  redirectUrl: string | null;
}

/** Inputs to `Box.logout()`. */
interface BoxLogoutOptions {
  /** Where to send the visitor after logout. Defaults to `"/"`. */
  redirectUrl?: string;
}

/**
 * AgentBox SDK exposed as the `Box` global inside every edge function.
 */
declare const Box: {
  /** Deno.Kv-compatible key-value store, scoped to this function. */
  readonly kv: Deno.Kv;

  /**
   * Resolve the current visitor from the request, or build a login redirect
   * URL when unauthenticated.
   *
   * Tokens are read only from per-call inputs (cookie / query string, or
   * the deprecated `request`) — never from process-level state — because
   * worker processes are reused across requests.
   */
  authn(options?: BoxAuthnOptions): Promise<BoxAuthnResult>;

  /**
   * Build a 302 `Response` that clears the visitor cookie and redirects
   * the browser. By default it redirects to `"/"`.
   */
  logout(options?: BoxLogoutOptions): Response;
};
