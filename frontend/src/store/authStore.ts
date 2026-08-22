import { create } from 'zustand';
import { persist } from 'zustand/middleware';

// Demo credentials for judges: username "demo", password "aether2026"
const DEMO_USERNAME = 'demo';
const DEMO_PASSWORD = 'aether2026';

export interface AuthStore {
  isAuthenticated: boolean;
  username: string | null;
  login: (username: string, password: string) => boolean;
  logout: () => void;
}

export const useAuthStore = create<AuthStore>()(
  persist(
    (set) => ({
      isAuthenticated: false,
      username: null,

      login: (username, password) => {
        if (username === DEMO_USERNAME && password === DEMO_PASSWORD) {
          set({ isAuthenticated: true, username });
          return true;
        }
        return false;
      },

      logout: () => set({ isAuthenticated: false, username: null }),
    }),
    {
      name: 'aether-auth-store',
    },
  ),
);
