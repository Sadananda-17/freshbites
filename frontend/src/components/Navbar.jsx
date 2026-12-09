import { Link, useLocation } from 'react-router-dom';
import { Trophy, UserCheck, Shield, Home, LogOut } from 'lucide-react';
import { useArcade } from '../context/ArcadeContext';

export default function Navbar({ onOpenAuth }) {
  const { playerData, signOutPlayer } = useArcade();
  const location = useLocation();
  const player = playerData?.player;

  const isActive = (path) =>
    location.pathname === path
      ? 'bg-orange-500/20 text-orange-300 border-orange-500/40'
      : 'text-slate-300 border-transparent hover:bg-white/5 hover:text-white';

  return (
    <header className="sticky top-0 z-40 border-b border-white/10 bg-[#060914]/90 backdrop-blur-md">
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-2 px-3 py-2.5 sm:px-4">
        <Link to="/" className="flex items-center gap-2.5 shrink-0">
          {/* Custom Fresh Bites Arcade Emblem */}
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-orange-500 via-amber-400 to-yellow-400 shadow-lg ring-1 ring-white/20">
            <svg viewBox="0 0 32 32" className="h-6 w-6 text-slate-950" fill="none">
              <path
                d="M7 8h11M7 16h8M7 8v16M20 8h5a4 4 0 0 1 0 8h-5m0 0h5.5a4 4 0 0 1 0 8H20V8Z"
                stroke="currentColor"
                strokeWidth="3"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
          </div>
          <div className="leading-tight">
            <p className="text-sm font-black tracking-wider text-white">FRESH BITES</p>
            <p className="text-[10px] font-extrabold uppercase tracking-widest text-amber-400">
              PLAY • EAT • WIN
            </p>
          </div>
        </Link>

        <nav className="flex items-center gap-1.5 sm:gap-2">
          <Link
            to="/"
            className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-semibold transition ${isActive('/')}`}
          >
            <Home className="h-3.5 w-3.5" />
            <span className="hidden sm:inline">Arena</span>
          </Link>

          <Link
            to="/leaderboard"
            className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-semibold transition ${isActive('/leaderboard')}`}
          >
            <Trophy className="h-3.5 w-3.5 text-yellow-400" />
            <span>Leaderboard</span>
          </Link>

          {player ? (
            <div className="flex items-center gap-1.5">
              <span className="inline-flex items-center gap-1.5 rounded-lg border border-emerald-500/30 bg-emerald-500/15 px-2.5 py-1.5 text-xs font-bold text-emerald-300">
                <UserCheck className="h-3.5 w-3.5" />
                <span>{player.player_code}</span>
              </span>
              <button
                onClick={signOutPlayer}
                title="Switch Player"
                className="rounded-lg border border-white/10 p-1.5 text-slate-400 hover:bg-white/10 hover:text-white"
              >
                <LogOut className="h-3.5 w-3.5" />
              </button>
            </div>
          ) : (
            <button
              onClick={onOpenAuth}
              className="rounded-lg bg-gradient-to-r from-orange-500 to-amber-400 px-3 py-1.5 text-xs font-extrabold text-slate-950 shadow hover:brightness-110"
            >
              Join & Play
            </button>
          )}

          <Link
            to="/admin"
            title="Admin Dashboard"
            className={`inline-flex items-center gap-1 rounded-lg border px-2 py-1.5 text-xs font-semibold transition ${isActive('/admin')}`}
          >
            <Shield className="h-3.5 w-3.5 text-cyan-400" />
            <span className="hidden md:inline">Admin</span>
          </Link>
        </nav>
      </div>
    </header>
  );
}
