import "server-only";

function read(name: string, fallback: string): string {
  return process.env[name] ?? fallback;
}

export const env = {
  publicUrl: read("NIROO_WEB_PUBLIC_URL", "http://localhost:8080"),
  apiUrl: read("NIROO_WEB_API_INTERNAL_URL", "http://localhost:8001"),
  identityUrl: read("NIROO_WEB_IDENTITY_INTERNAL_URL", "http://localhost:8091"),
  identityPublicUrl: read("NIROO_WEB_IDENTITY_PUBLIC_URL", "http://localhost:8080/identity"),
  apiPublicUrl: read("NIROO_WEB_API_PUBLIC_URL", "http://localhost:8080/api"),
  chatPublicUrl: read("NIROO_WEB_CHAT_PUBLIC_URL", "http://localhost:8080/chat"),
  /** Only the previous Core has the browser companion. */
  companion: read("NIROO_WEB_LEGACY_COMPANION", "false") === "true",
  clientId: read("NIROO_WEB_CLIENT_ID", "niroo-web"),
  clientSecret: read("NIROO_WEB_CLIENT_SECRET", "dev-web-secret"),
  sessionSecret: read("NIROO_WEB_SESSION_SECRET", "dev-session-secret-change-me-32-bytes!"),
  secureCookies: read("NIROO_WEB_SECURE_COOKIES", "false") === "true",
  hireCoreUrl: /^https?:\/\//.test(read("NIROO_WEB_HIRE_CORE_URL", ""))
    ? read("NIROO_WEB_HIRE_CORE_URL", "").replace(/\/+$/, "")
    : null,
};
