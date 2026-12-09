import { useCallback, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { Play, Trophy, AlertCircle, Zap, RotateCcw } from 'lucide-react';
import { apiFetch } from '../api/client';
import { useArcade } from '../context/ArcadeContext';
import PaymentModal from '../components/PaymentModal';

export default function TimerGamePage({ onOpenAuth }) {
  const { playerData, refreshPlayer } = useArcade();
  const [statusData, setStatusData] = useState(null);
  const [topLeaders, setTopLeaders] = useState([]);
  const [phase, setPhase] = useState('IDLE'); // IDLE | WAITING | GREEN | RESULT | FALSE_START
  const [activeAttemptId, setActiveAttemptId] = useState(null);
  const [lastResult, setLastResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [showPay, setShowPay] = useState(false);

  const timeoutRef = useRef(null);
  const greenShownPerfRef = useRef(0);

  const loadLeaderboard = useCallback(async () => {
    try {
      const lb = await apiFetch('/leaderboard/?page_size=5', { auth: 'optional-player' });
      setTopLeaders(lb.results || []);
    } catch {
      // ignore transient error
    }
  }, []);

  const loadStatus = useCallback(async () => {
    if (!playerData?.player) return;
    try {
      const res = await apiFetch('/games/timer/status/', { auth: 'player' });
      setStatusData(res);
    } catch (err) {
      setError(err.message);
    }
  }, [playerData?.player]);

  useEffect(() => {
    loadStatus();
    loadLeaderboard();
    return () => {
      if (timeoutRef.current) clearTimeout(timeoutRef.current);
    };
  }, [loadStatus, loadLeaderboard]);

  const handleStart = async () => {
    if (busy) return;
    setError('');
    setLastResult(null);
    setBusy(true);
    try {
      const res = await apiFetch('/games/timer/start/', {
        method: 'POST',
        auth: 'player',
      });
      const attempt = res.attempt;
      setActiveAttemptId(attempt.id);
      setPhase('WAITING');

      if (timeoutRef.current) clearTimeout(timeoutRef.current);
      timeoutRef.current = setTimeout(() => {
        requestAnimationFrame(() => {
          greenShownPerfRef.current = performance.now();
          setPhase('GREEN');
        });
      }, attempt.delay_ms || 2500);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const handleTap = async () => {
    if (!activeAttemptId || busy) return;

    if (phase === 'WAITING') {
      if (timeoutRef.current) clearTimeout(timeoutRef.current);
      setPhase('FALSE_START');
      setBusy(true);
      try {
        const res = await apiFetch('/games/timer/stop/', {
          method: 'POST',
          auth: 'player',
          body: JSON.stringify({
            attempt_id: activeAttemptId,
            false_start: true,
          }),
        });
        setLastResult(res);
        setActiveAttemptId(null);
        await Promise.all([loadStatus(), refreshPlayer(), loadLeaderboard()]);
      } catch (err) {
        setError(err.message);
      } finally {
        setBusy(false);
      }
      return;
    }

    if (phase === 'GREEN') {
      const reactionMs = Math.max(1, Math.round(performance.now() - greenShownPerfRef.current));
      setBusy(true);
      try {
        const res = await apiFetch('/games/timer/stop/', {
          method: 'POST',
          auth: 'player',
          body: JSON.stringify({
            attempt_id: activeAttemptId,
            reaction_ms: reactionMs,
            false_start: false,
          }),
        });
        setLastResult(res);
        setPhase('RESULT');
        setActiveAttemptId(null);
        await Promise.all([loadStatus(), refreshPlayer(), loadLeaderboard()]);
      } catch (err) {
        setError(err.message);
      } finally {
        setBusy(false);
      }
    }
  };

  if (!playerData?.player) {
    return (
      <div className="mx-auto max-w-lg px-4 py-12 text-center">
        <div className="arcade-card rounded-2xl p-8">
          <h1 className="text-2xl font-black text-white">Beat the Time</h1>
          <p className="mt-2 text-sm text-slate-300">Enter your display name first to play.</p>
          <button
            onClick={onOpenAuth}
            className="mt-5 rounded-xl bg-gradient-to-r from-emerald-400 to-cyan-400 px-6 py-3 text-sm font-black text-slate-950"
          >
            Enter Display Name
          </button>
        </div>
      </div>
    );
  }

  const playable = statusData?.has_playable_entry;
  const best = statusData?.best_score;

  return (
    <div className="mx-auto max-w-3xl px-4 py-6 space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-xs font-bold uppercase tracking-widest text-emerald-400">
            Reaction-Time Challenge • Lower ms = Higher Rank
          </p>
          <h1 className="text-2xl sm:text-3xl font-black text-white">Beat the Time</h1>
        </div>
        <Link
          to="/leaderboard"
          className="inline-flex items-center gap-1.5 rounded-xl border border-yellow-400/30 bg-yellow-400/10 px-4 py-2 text-xs font-black text-yellow-300"
        >
          <Trophy className="h-4 w-4" />
          {best ? `Your Rank: #${best.rank} (${best.best_reaction_ms}ms)` : 'Leaderboard'}
        </Link>
      </div>

      {/* Top 5 Live Leaderboard */}
      <div className="arcade-card rounded-2xl p-4">
        <div className="flex items-center justify-between mb-2">
          <span className="flex items-center gap-1.5 text-xs font-black uppercase tracking-wider text-yellow-300">
            <Trophy className="h-3.5 w-3.5" /> Top Fastest Players
          </span>
          <Link to="/leaderboard" className="text-[11px] font-bold text-orange-400 hover:underline">
            View All →
          </Link>
        </div>
        {topLeaders.length === 0 ? (
          <p className="text-xs text-slate-400">No scores yet — be #1!</p>
        ) : (
          <div className="grid gap-1.5 sm:grid-cols-5">
            {topLeaders.map((row) => (
              <div
                key={row.player_code}
                className={`rounded-xl border px-2.5 py-2 text-xs ${
                  row.player_code === playerData.player.player_code
                    ? 'border-emerald-400/60 bg-emerald-500/15'
                    : 'border-white/10 bg-black/30'
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="font-black text-yellow-300">#{row.rank}</span>
                  <span className="font-mono font-bold text-emerald-300">{row.reaction_ms} ms</span>
                </div>
                <p className="mt-0.5 truncate font-bold text-white">{row.display_name}</p>
              </div>
            ))}
          </div>
        )}
      </div>

      {error && (
        <div className="flex items-center gap-2 rounded-xl border border-red-500/40 bg-red-500/10 p-3.5 text-xs text-red-200">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Main Reaction Arena */}
      <div className="arcade-card rounded-3xl p-5 sm:p-8 text-center">
        {phase === 'WAITING' || phase === 'GREEN' ? (
          <div
            role="button"
            tabIndex={0}
            onPointerDown={handleTap}
            className={`cursor-pointer select-none rounded-2xl border-2 px-6 py-20 sm:py-24 transition-colors duration-75 ${
              phase === 'GREEN'
                ? 'border-emerald-200 bg-emerald-500 text-slate-950 shadow-[0_0_60px_rgba(16,185,129,0.85)]'
                : 'border-rose-500/60 bg-rose-950/70 text-white'
            }`}
          >
            {phase === 'GREEN' ? (
              <div className="animate-pop-in">
                <Zap className="mx-auto h-14 w-14 text-slate-950 mb-3" />
                <p className="text-4xl sm:text-6xl font-black tracking-tight">TAP NOW!</p>
                <p className="mt-2 text-sm font-bold">Tap anywhere on this green screen!</p>
              </div>
            ) : (
              <div>
                <p className="text-3xl sm:text-5xl font-black text-amber-300">WAIT FOR GREEN...</p>
                <p className="mt-3 text-xs sm:text-sm text-rose-200">
                  Do NOT tap yet! Early tap = False Start.
                </p>
              </div>
            )}
          </div>
        ) : phase === 'FALSE_START' ? (
          <div className="animate-pop-in rounded-2xl border border-rose-500/50 bg-rose-500/15 px-6 py-12">
            <p className="text-3xl sm:text-4xl font-black text-rose-300">FALSE START!</p>
            <p className="mt-2 text-sm text-slate-200">
              You tapped before the bright green signal appeared.
            </p>
            <button
              onClick={() => (playable ? setPhase('IDLE') : setShowPay(true))}
              className="mt-6 inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-orange-500 to-yellow-400 px-6 py-3 text-sm font-black text-slate-950"
            >
              <RotateCcw className="h-4 w-4" />
              {playable ? 'Try Again' : 'Pay ₹5 & Play Again'}
            </button>
          </div>
        ) : phase === 'RESULT' && lastResult ? (
          <div className="animate-pop-in rounded-2xl border border-emerald-400/40 bg-emerald-500/10 px-6 py-10">
            <p className="text-xs font-bold uppercase tracking-widest text-emerald-300">
              Reaction Time Recorded!
            </p>
            <p className="mt-2 font-mono text-5xl sm:text-7xl font-black text-white">
              {lastResult.attempt.reaction_time_ms}
              <span className="ml-2 text-2xl text-emerald-300">ms</span>
            </p>
            {lastResult.attempt.is_suspicious ? (
              <p className="mt-2 text-xs font-bold text-amber-300">
                Flagged for admin review ({lastResult.attempt.suspicious_reason})
              </p>
            ) : (
              <p className="mt-2 text-sm font-bold text-yellow-300">
                Live Leaderboard Rank: #{lastResult.status?.best_score?.rank || '—'}{' '}
                {lastResult.is_new_best ? '• New Personal Best!' : ''}
              </p>
            )}
            <div className="mt-6 flex flex-wrap justify-center gap-3">
              <button
                onClick={() => (playable ? setPhase('IDLE') : setShowPay(true))}
                className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-emerald-400 to-cyan-400 px-6 py-3 text-sm font-black text-slate-950"
              >
                <RotateCcw className="h-4 w-4" />
                {playable ? 'Play Next Attempt' : 'Pay ₹5 & Play Again'}
              </button>
              <Link
                to="/leaderboard"
                className="rounded-xl border border-white/15 bg-white/5 px-5 py-3 text-sm font-bold text-white hover:bg-white/10"
              >
                View Leaderboard
              </Link>
            </div>
          </div>
        ) : (
          <div className="py-10">
            <p className="text-sm text-slate-300 max-w-md mx-auto">
              Press <strong>START</strong>, watch the waiting screen, and tap the instant it flashes{' '}
              <strong className="text-emerald-400">BRIGHT GREEN</strong>!
            </p>
            <div className="mt-6">
              {playable ? (
                <button
                  onClick={handleStart}
                  disabled={busy}
                  className="inline-flex w-full max-w-xs items-center justify-center gap-2 rounded-2xl bg-gradient-to-r from-emerald-400 to-cyan-400 py-4 text-lg font-black text-slate-950 shadow-xl hover:brightness-110"
                >
                  <Play className="h-5 w-5 fill-current" />
                  START CHALLENGE
                </button>
              ) : (
                <button
                  onClick={() => setShowPay(true)}
                  className="inline-flex w-full max-w-xs items-center justify-center gap-2 rounded-2xl bg-gradient-to-r from-orange-500 to-yellow-400 py-4 text-sm font-black text-slate-950 shadow-xl"
                >
                  Pay ₹5 & Unlock Attempt
                </button>
              )}
            </div>
          </div>
        )}
      </div>

      {/* Recent Attempts */}
      {statusData?.attempts?.length > 0 && (
        <div className="arcade-card rounded-2xl p-5">
          <h2 className="text-sm font-black uppercase tracking-wider text-slate-300">
            Your Recent Reaction Attempts
          </h2>
          <div className="mt-3 grid gap-2 sm:grid-cols-3">
            {statusData.attempts.slice(0, 6).map((a) => (
              <div
                key={a.id}
                className="flex items-center justify-between rounded-xl border border-white/10 bg-black/30 px-3.5 py-2.5 text-xs"
              >
                <span className="text-slate-400">#{a.id}</span>
                {a.is_false_start ? (
                  <span className="font-bold text-rose-300">False Start</span>
                ) : a.reaction_time_ms != null ? (
                  <span className="font-mono font-black text-emerald-300">
                    {a.reaction_time_ms} ms
                  </span>
                ) : (
                  <span className="text-amber-300">Pending</span>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      <PaymentModal
        isOpen={showPay}
        gameType="BEAT_THE_TIMER"
        onClose={() => setShowPay(false)}
        onUnlocked={loadStatus}
      />
    </div>
  );
}
