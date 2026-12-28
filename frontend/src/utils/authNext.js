/* Where to go after signing in.

   A page behind the login (an e-mailed link to /anfragen/<id>, a bookmark)
   sends the visitor to /auth and says where they were going: ProtectedRoute
   in the router state (`from`), the API client after an expired session in
   the address (`?next=`). Signing in used to drop both and land on the start
   page, so the link in "Neue Anfrage über Ihre Website" opened Heute instead
   of the enquiry.

   Only a path inside this app is accepted: it must start with one "/", must
   not be protocol-relative ("//evil.example") or a backslash trick, and must
   not lead back to the sign-in itself. Anything else is null and the caller
   uses its default. Kept free of React so it is tested under plain node. */

const MAX = 500;

export function safeNext(raw) {
  if (typeof raw !== 'string') return null;
  const s = raw.trim();
  if (!s || s.length > MAX) return null;
  if (s[0] !== '/' || s[1] === '/' || s[1] === '\\') return null;
  for (let i = 0; i < s.length; i += 1) {
    const c = s.charCodeAt(i);
    if (c < 32 || c === 127) return null;
  }
  if (s.includes('\\')) return null;
  const path = s.split(/[?#]/)[0];
  if (path === '/auth' || path.startsWith('/auth/') || path === '/onboarding') return null;
  return s;
}

/** The target from router state (`{from: location}`) or `?next=`. */
export function nextFrom(state, search) {
  const from = state && state.from;
  if (from && typeof from === 'object' && typeof from.pathname === 'string') {
    const fromState = safeNext(`${from.pathname}${from.search || ''}${from.hash || ''}`);
    if (fromState) return fromState;
  }
  try {
    return safeNext(new URLSearchParams(search || '').get('next'));
  } catch {
    return null;
  }
}
