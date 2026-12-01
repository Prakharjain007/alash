/**
 * The website's Content Security Policy, sent per request with a fresh nonce (src/proxy.ts).
 *
 * Scripts run only when they carry the nonce Next.js adds to its own tags; 'strict-dynamic' lets
 * those trusted scripts load the few third-party scripts we use (Razorpay checkout, Google Picker),
 * and nothing else. Everything a page talks to is listed here, so an injected script can't load
 * code or send data anywhere new.
 */
export function contentSecurityPolicy(
  nonce: string,
  dev = process.env.NODE_ENV !== "production",
  /** The studio's embeddable enquiry form may be framed by the studio's own website (any https site). */
  embeddable = false,
): string {
  const directives: Record<string, string[]> = {
    "default-src": ["'self'"],
    "script-src": [
      "'self'",
      `'nonce-${nonce}'`,
      "'strict-dynamic'",
      "'wasm-unsafe-eval'", // MediaPipe's WebAssembly (guest selfie liveness)
      // Only browsers without 'strict-dynamic' read these hosts.
      "https://checkout.razorpay.com",
      "https://apis.google.com",
      ...(dev ? ["'unsafe-eval'"] : []), // React's dev tooling
    ],
    // Inline style attributes come from React and from Razorpay's / Google's widgets.
    "style-src": ["'self'", "'unsafe-inline'"],
    "img-src": ["'self'", "data:", "blob:", "https:"],
    "font-src": ["'self'", "data:"],
    // Films in galleries play straight from storage with signed links.
    "media-src": ["'self'", "blob:", "https://*.r2.cloudflarestorage.com"],
    "worker-src": ["'self'", "blob:"],
    "connect-src": [
      "'self'",
      "https://*.r2.cloudflarestorage.com", // direct uploads with signed links
      "https://storage.googleapis.com", // MediaPipe face model
      "https://www.googleapis.com",
      "https://api.razorpay.com",
      "https://lumberjack.razorpay.com",
      ...(dev ? ["http://localhost:*", "ws://localhost:*"] : []),
    ],
    "frame-src": [
      // The quotation designer's live preview: a PDF the page itself fetched (never another site).
      "blob:",
      "https://api.razorpay.com",
      "https://checkout.razorpay.com",
      "https://docs.google.com",
      "https://drive.google.com",
      "https://accounts.google.com",
    ],
    "object-src": ["'none'"],
    "base-uri": ["'self'"],
    "form-action": ["'self'", "https://api.razorpay.com"],
    "frame-ancestors": embeddable ? ["https:", ...(dev ? ["http://localhost:*"] : [])] : ["'none'"],
  };
  const policy = Object.entries(directives).map(([name, values]) => `${name} ${values.join(" ")}`);
  if (!dev) policy.push("upgrade-insecure-requests");
  return policy.join("; ");
}

/** A fresh, unguessable nonce for one response. */
export function newNonce(): string {
  const bytes = new Uint8Array(16);
  crypto.getRandomValues(bytes);
  return btoa(String.fromCharCode(...bytes));
}
