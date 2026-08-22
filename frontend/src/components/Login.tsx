import { useState } from 'react';
import { useAuthStore } from '@/store/authStore';

export default function Login() {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState(false);
  const login = useAuthStore((s) => s.login);

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const ok = login(username, password);
    if (!ok) {
      setError(true);
      return;
    }
    setError(false);
  }

  return (
    <div className="h-screen w-screen flex items-center justify-center bg-background">
      <form
        onSubmit={handleSubmit}
        className="w-full max-w-sm bg-white border border-border rounded-lg shadow-sm p-8 flex flex-col gap-4"
      >
        <div className="mb-2">
          <h1 className="text-lg font-bold tracking-tight text-foreground">Aether</h1>
          <p className="text-xs text-muted-foreground">Sign in to continue to your adaptive tutor</p>
        </div>

        <div className="flex flex-col gap-1">
          <label htmlFor="username" className="text-xs font-semibold text-muted-foreground uppercase tracking-wide">
            Username
          </label>
          <input
            id="username"
            type="text"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            className="px-3 py-2 rounded-lg border border-border text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
            autoComplete="username"
          />
        </div>

        <div className="flex flex-col gap-1">
          <label htmlFor="password" className="text-xs font-semibold text-muted-foreground uppercase tracking-wide">
            Password
          </label>
          <input
            id="password"
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="px-3 py-2 rounded-lg border border-border text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
            autoComplete="current-password"
          />
        </div>

        {error && (
          <p className="text-xs text-red-600">Incorrect username or password. Please try again.</p>
        )}

        <button
          type="submit"
          className="mt-2 px-6 py-3 rounded-lg bg-blue-600 text-white font-semibold shadow hover:bg-blue-700 transition-colors"
        >
          Log in
        </button>

        <p className="text-[11px] text-muted-foreground text-center">
          Demo login: <span className="font-mono">demo</span> / <span className="font-mono">aether2026</span>
        </p>
      </form>
    </div>
  );
}
