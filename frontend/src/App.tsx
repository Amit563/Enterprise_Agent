import { useEffect, useRef, useState } from "react";

import { type AuthenticatedUser, login, logout, refresh } from "./api/auth";
import { ApiError } from "./api/client";
import { Footer } from "./components/Footer";
import { Header } from "./components/Header";
import { LoginForm } from "./components/LoginForm";

export default function App() {
  const [accessToken, setAccessToken] = useState<string | null>(null);
  const [user, setUser] = useState<AuthenticatedUser | null>(null);
  const [restoring, setRestoring] = useState(true);
  const restorationStarted = useRef(false);

  useEffect(() => {
    if (restorationStarted.current) {
      return;
    }
    restorationStarted.current = true;
    void refresh()
      .then((response) => {
        setAccessToken(response.access_token);
        setUser(response.user);
      })
      .catch(() => undefined)
      .finally(() => setRestoring(false));
  }, []);

  async function signIn(username: string, password: string) {
    const response = await login(username, password);
    setAccessToken(response.access_token);
    setUser(response.user);
  }

  async function signOut() {
    if (!accessToken) return;
    try {
      await logout(accessToken);
    } catch (error) {
      if (!(error instanceof ApiError) || error.status !== 401) throw error;
    } finally {
      setAccessToken(null);
      setUser(null);
    }
  }

  return (
    <div className="app-shell">
      <Header onLogout={() => void signOut()} username={user?.username} />
      {restoring ? (
        <main className="landing">
          <p className="status status-loading">Restoring local session…</p>
        </main>
      ) : user ? (
        <main className="landing" id="top">
          <section className="hero" aria-labelledby="page-title">
            <p className="eyebrow">Authenticated local session</p>
            <h1 id="page-title">Welcome, {user.username}</h1>
            <p className="hero-copy">
              Your access token is retained only in memory. Refresh credentials remain in a secure
              HttpOnly cookie.
            </p>
          </section>
          <section className="foundation-grid" aria-label="Authenticated account details">
            <article className="card">
              <h2>Role</h2>
              <p>{user.role_code}</p>
            </article>
            <article className="card">
              <h2>Permissions</h2>
              <p>{user.permissions.length} granted by the fixed, least-privilege registry.</p>
            </article>
            <article className="card">
              <h2>Session</h2>
              <p>Protected APIs verify account status, token version, and active session state.</p>
            </article>
          </section>
        </main>
      ) : (
        <main className="landing" id="top">
          <section className="hero" aria-labelledby="page-title">
            <p className="eyebrow">Enterprise AI Assistant</p>
            <h1 id="page-title">Company AI</h1>
            <p className="hero-copy">
              Sign in with an account activated through the local, interactive administrator
              process.
            </p>
            <LoginForm onSubmit={signIn} />
          </section>
        </main>
      )}
      <Footer />
    </div>
  );
}
