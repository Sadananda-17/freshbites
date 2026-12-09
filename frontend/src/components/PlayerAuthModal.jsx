import { useState } from 'react';
import { X, UserPlus, KeyRound, Sparkles } from 'lucide-react';
import { apiFetch } from '../api/client';
import { useArcade } from '../context/ArcadeContext';

function getBrowserKey() {
  let key = localStorage.getItem('fb_browser_key');
  if (!key) {
    key =
      (typeof crypto !== 'undefined' && crypto.randomUUID && crypto.randomUUID()) ||
      `fb-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
    localStorage.setItem('fb_browser_key', key);
  }
  return key;
}

export default function PlayerAuthModal({ isOpen, onClose }) {
  const { signInWithPayload } = useArcade();
  const [mode, setMode] = useState('register');
  const [displayName, setDisplayName] = useState('');
  const [playerCode, setPlayerCode] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  if (!isOpen) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      if (mode === 'register') {
        const res = await apiFetch('/players/register/', {
          method: 'POST',
          auth: 'optional-player',
          body: JSON.stringify({
            display_name: displayName,
            browser_key: getBrowserKey(),
          }),
        });
        signInWithPayload(res);
        onClose();
      } else {
        const res = await apiFetch('/players/resume/', {
          method: 'POST',
          body: JSON.stringify({ player_code: playerCode }),
        });
        signInWithPayload(res);
        onClose();
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 p-4 backdrop-blur-sm">
      <div className="arcade-card animate-pop-in relative w-full max-w-md rounded-2xl p-6">
        <button
          onClick={onClose}
          className="absolute right-4 top-4 rounded-lg p-1.5 text-slate-400 hover:bg-white/10 hover:text-white"
        >
          <X className="h-5 w-5" />
        </button>

        <div className="flex items-center gap-2 text-amber-400 text-xs font-bold uppercase tracking-wider">
          <Sparkles className="h-4 w-4" /> Mukka Srinivas University
        </div>
        <h2 className="mt-1 text-2xl font-black text-white">
          {mode === 'register' ? 'Enter Your Player Name' : 'Return With Player ID'}
        </h2>
        <p className="mt-1 text-xs text-slate-400">
          {mode === 'register'
            ? 'No email, no OTP, no phone number needed. Just pick a cool display name!'
            : 'Already registered on another phone? Enter your FB-XXXXXX Player ID.'}
        </p>

        <div className="mt-4 grid grid-cols-2 gap-2 rounded-xl bg-black/30 p-1">
          <button
            type="button"
            onClick={() => {
              setMode('register');
              setError('');
            }}
            className={`flex items-center justify-center gap-1.5 rounded-lg py-2 text-xs font-bold transition ${
              mode === 'register' ? 'bg-orange-500 text-slate-950' : 'text-slate-300 hover:text-white'
            }`}
          >
            <UserPlus className="h-3.5 w-3.5" /> New Player
          </button>
          <button
            type="button"
            onClick={() => {
              setMode('resume');
              setError('');
            }}
            className={`flex items-center justify-center gap-1.5 rounded-lg py-2 text-xs font-bold transition ${
              mode === 'resume' ? 'bg-orange-500 text-slate-950' : 'text-slate-300 hover:text-white'
            }`}
          >
            <KeyRound className="h-3.5 w-3.5" /> Have Player ID
          </button>
        </div>

        {error && (
          <div className="mt-4 rounded-xl border border-red-500/40 bg-red-500/10 px-3.5 py-2.5 text-xs font-medium text-red-200">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-4 space-y-4">
          {mode === 'register' ? (
            <div>
              <label className="block text-xs font-semibold text-slate-300">
                Player Display Name *
              </label>
              <input
                type="text"
                required
                minLength={2}
                maxLength={50}
                value={displayName}
                onChange={(e) => setDisplayName(e.target.value)}
                placeholder="e.g. Sigma Boy, King 07, Shadow, RockStar"
                className="mt-1.5 w-full rounded-xl border border-white/15 bg-slate-900/90 px-4 py-3 text-base font-semibold text-white placeholder-slate-500 focus:border-orange-500 focus:outline-none"
              />
            </div>
          ) : (
            <div>
              <label className="block text-xs font-semibold text-slate-300">Player ID *</label>
              <input
                type="text"
                required
                value={playerCode}
                onChange={(e) => setPlayerCode(e.target.value.toUpperCase())}
                placeholder="e.g. FB-ABC123"
                className="mt-1.5 w-full rounded-xl border border-white/15 bg-slate-900/90 px-4 py-3 text-base font-mono uppercase text-white placeholder-slate-500 focus:border-orange-500 focus:outline-none"
              />
            </div>
          )}

          <button
            type="submit"
            disabled={loading}
            className="w-full rounded-xl bg-gradient-to-r from-orange-500 via-amber-400 to-yellow-400 py-3.5 text-sm font-black text-slate-950 shadow-lg transition hover:brightness-110 disabled:opacity-60"
          >
            {loading
              ? 'Creating Player ID...'
              : mode === 'register'
                ? 'Get My Player ID & Enter Arena'
                : 'Continue Playing'}
          </button>
        </form>
      </div>
    </div>
  );
}
