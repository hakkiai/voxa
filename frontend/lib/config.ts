/**
 * Central frontend config. To point the site at a differently hosted backend,
 * set NEXT_PUBLIC_API_URL (e.g. in frontend/.env.local). The dubbing API's own
 * base URL and key live in the backend: see backend/.env.example.
 */
export const API_BASE_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(
  /\/$/,
  "",
);
