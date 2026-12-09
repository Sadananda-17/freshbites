import { lazy, Suspense, useState } from 'react';
import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { ArcadeProvider } from './context/ArcadeContext';
import Navbar from './components/Navbar';
import PlayerAuthModal from './components/PlayerAuthModal';
import HomePage from './pages/HomePage';
import LeaderboardPage from './pages/LeaderboardPage';
import TimerGamePage from './pages/TimerGamePage';
import SpinGamePage from './pages/SpinGamePage';
import DontTapRedPage from './pages/DontTapRedPage';

const AdminLoginPage = lazy(() => import('./pages/AdminLoginPage'));
const AdminDashboardPage = lazy(() => import('./pages/AdminDashboardPage'));

export default function App() {
  const [authOpen, setAuthOpen] = useState(false);

  return (
    <ArcadeProvider>
      <BrowserRouter>
        <div className="min-h-screen flex flex-col">
          <Navbar onOpenAuth={() => setAuthOpen(true)} />
          <main className="flex-1">
            <Suspense
              fallback={
                <div className="py-16 text-center text-sm text-slate-400">Loading...</div>
              }
            >
              <Routes>
                <Route path="/" element={<HomePage onOpenAuth={() => setAuthOpen(true)} />} />
                <Route path="/leaderboard" element={<LeaderboardPage />} />
                <Route
                  path="/games/timer"
                  element={<TimerGamePage onOpenAuth={() => setAuthOpen(true)} />}
                />
                <Route
                  path="/games/spin"
                  element={<SpinGamePage onOpenAuth={() => setAuthOpen(true)} />}
                />
                <Route
                  path="/games/red"
                  element={<DontTapRedPage onOpenAuth={() => setAuthOpen(true)} />}
                />
                <Route path="/admin/login" element={<AdminLoginPage />} />
                <Route path="/admin" element={<AdminDashboardPage />} />
              </Routes>
            </Suspense>
          </main>
          <footer className="border-t border-white/10 py-5 text-center text-xs text-slate-500">
            FRESH BITES • PLAY • EAT • WIN • Mukka Srinivas University
          </footer>
          <PlayerAuthModal isOpen={authOpen} onClose={() => setAuthOpen(false)} />
        </div>
      </BrowserRouter>
    </ArcadeProvider>
  );
}
