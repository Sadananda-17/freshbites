import { useCallback, useEffect, useRef, useState } from 'react';
import { Target, Play, RotateCcw, Gift, AlertCircle, ShieldAlert } from 'lucide-react';
import { apiFetch } from '../api/client';
import { useArcade } from '../context/ArcadeContext';
import PaymentModal from '../components/PaymentModal';

export default function DontTapRedPage({ onOpenAuth }) {
  const { playerData, refreshPlayer } = useArcade();
  const [statusData, setStatusData] = useState(null);
  const [phase, setPhase] = useState('IDLE'); // IDLE | PLAYING | RESULT
  const [attemptId, setAttemptId] = useState(null);
  const [timeLeft, setTimeLeft] = useState(45);
  const [score, setScore] = useState(0);
  const [targets, setTargets] = useState([]);
  const [finishData, setFinishData] = useState(null);
  const [hitRedEnd, setHitRedEnd] = useState(false);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [showPay, setShowPay] = useState(false);

  const scoreRef = useRef(0);
  const phaseRef = useRef('IDLE');
  const attemptIdRef = useRef(null);
  const countdownRef = useRef(null);
  const spawnerRef = useRef(null);
  const targetCounterRef = useRef(0);

  const loadStatus = useCallback(async () => {
    if (!playerData?.player) return;
    try {
      const res = await apiFetch('/games/red/status/', { auth: 'player' });
      setStatusData(res);
      setTimeLeft(res.duration_seconds || 45);
    } catch (err) {
      setError(err.message);
    }
  }, [playerData?.player]);

  useEffect(() => {
    loadStatus();
    return () => {
      clearInterval(countdownRef.current);
      clearTimeout(spawnerRef.current);
    };
  }, [loadStatus]);

  const stopAllLoops = () => {
    clearInterval(countdownRef.current);
    clearTimeout(spawnerRef.current);
  };

  const finishGame = useCallback(
    async (hitRed) => {
      if (phaseRef.current !== 'PLAYING') return;
      phaseRef.current = 'RESULT';
      stopAllLoops();
      setTargets([]);
      setHitRedEnd(hitRed);
      setPhase('RESULT');
      setBusy(true);

      try {
        const res = await apiFetch('/games/red/finish/', {
          method: 'POST',
          auth: 'player',
          body: JSON.stringify({
            attempt_id: attemptIdRef.current,
            score: scoreRef.current,
            hit_red: hitRed,
          }),
        });
        setFinishData(res);
        await Promise.all([loadStatus(), refreshPlayer()]);
      } catch (err) {
        setError(err.message);
      } finally {
        setBusy(false);
      }
    },
    [loadStatus, refreshPlayer]
  );

  const scheduleNextSpawn = useCallback((elapsedSeconds) => {
    if (phaseRef.current !== 'PLAYING') return;

    // Gradual difficulty ramp: faster spawn and slightly higher red probability as score/time progresses
    const currentScore = scoreRef.current;
    const intervalMs = Math.max(290, 620 - currentScore * 3 - elapsedSeconds * 3);
    const lifetimeMs = Math.max(950, 1750 - currentScore * 7);
    const redChance = Math.min(0.42, 0.22 + currentScore * 0.0025);

    const id = ++targetCounterRef.current;
    const isRed = Math.random() < redChance;
    const newTarget = {
      id,
      isRed,
      x: 10 + Math.random() * 76, // % inside arena
      y: 12 + Math.random() * 72,
    };

    setTargets((prev) => [...prev.slice(-6), newTarget]);

    setTimeout(() => {
      setTargets((prev) => prev.filter((t) => t.id !== id));
    }, lifetimeMs);

    spawnerRef.current = setTimeout(() => {
      scheduleNextSpawn(elapsedSeconds + intervalMs / 1000);
    }, intervalMs);
  }, []);

  const handleStart = async () => {
    if (busy) return;
    setError('');
    setFinishData(null);
    setBusy(true);
    try {
      const res = await apiFetch('/games/red/start/', {
        method: 'POST',
        auth: 'player',
      });
      const dur = res.duration_seconds || 45;
      attemptIdRef.current = res.attempt.attempt_id;
      setAttemptId(res.attempt.attempt_id);
      scoreRef.current = 0;
      setScore(0);
      setTimeLeft(dur);
      setTargets([]);
      setHitRedEnd(false);
      phaseRef.current = 'PLAYING';
      setPhase('PLAYING');

      let remaining = dur;
      countdownRef.current = setInterval(() => {
        remaining -= 1;
        setTimeLeft(remaining);
        if (remaining <= 0) {
          finishGame(false);
        }
      }, 1000);

      scheduleNextSpawn(0);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const handleTargetTap = (target) => {
    if (phaseRef.current !== 'PLAYING') return;
    if (target.isRed) {
      finishGame(true);
      return;
    }
    setTargets((prev) => prev.filter((t) => t.id !== target.id));
    scoreRef.current += 1;
    setScore(scoreRef.current);
  };

  if (!playerData?.player) {
    return (
      <div className="mx-auto max-w-lg px-4 py-12 text-center">
        <div className="arcade-card rounded-2xl p-8">
          <h1 className="text-2xl font-black text-white">Don&apos;t Tap Red</h1>
          <p className="mt-2 text-sm text-slate-300">Enter your display name first to play.</p>
          <button
            onClick={onOpenAuth}
            className="mt-5 rounded-xl bg-gradient-to-r from-orange-500 to-yellow-400 px-6 py-3 text-sm font-black text-slate-950"
          >
            Enter Display Name
          </button>
        </div>
      </div>
    );
  }

  const tiers = statusData?.tiers || { 20: 80, 10: 60, 5: 40 };
  const stock = statusData?.chikki_stock || { 20: 0, 10: 0, 5: 0, total: 0 };

  return (
    <div className="mx-auto max-w-3xl px-4 py-6 space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-xs font-bold uppercase tracking-widest text-orange-400">
            Tap GREEN (+1) • Avoid RED (Game Over)
          </p>
          <h1 className="text-2xl sm:text-3xl font-black text-white">Don&apos;t Tap Red</h1>
        </div>
        <div className="rounded-xl border border-amber-400/30 bg-amber-400/10 px-3 py-1.5 text-xs font-bold text-amber-200">
          Chikkis Left: {stock.total} (₹20: {stock['20']} • ₹10: {stock['10']} • ₹5: {stock['5']})
        </div>
      </div>

      {/* Prize Thresholds */}
      <div className="grid grid-cols-3 gap-2 text-center text-xs">
        <div className="arcade-card rounded-xl py-2 px-2">
          <p className="text-slate-400">{tiers['5']}+ pts</p>
          <p className="font-black text-emerald-300">₹5 Chikki</p>
        </div>
        <div className="arcade-card rounded-xl py-2 px-2">
          <p className="text-slate-400">{tiers['10']}+ pts</p>
          <p className="font-black text-cyan-300">₹10 Chikki</p>
        </div>
        <div className="arcade-card rounded-xl py-2 px-2">
          <p className="text-slate-400">{tiers['20']}+ pts</p>
          <p className="font-black text-yellow-300">₹20 Chikki</p>
        </div>
      </div>

      {statusData?.already_won_chikki && (
        <div className="rounded-xl border border-cyan-500/30 bg-cyan-500/10 px-4 py-2.5 text-xs text-cyan-200">
          You have already won 1 Chikki this event ({statusData.claimed_chikki?.title}:{' '}
          <span className="font-mono font-black text-yellow-300">
            {statusData.claimed_chikki?.coupon_code}
          </span>
          ). You can still play for fun & high scores!
        </div>
      )}

      {error && (
        <div className="flex items-center gap-2 rounded-xl border border-red-500/40 bg-red-500/10 p-3.5 text-xs text-red-200">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Play Arena */}
      <div className="arcade-card rounded-3xl p-4 sm:p-6">
        {phase === 'PLAYING' ? (
          <div>
            <div className="mb-3 flex items-center justify-between rounded-2xl bg-black/40 px-4 py-2.5">
              <div>
                <p className="text-[11px] font-bold uppercase text-slate-400">Score</p>
                <p className="font-mono text-2xl font-black text-emerald-400">{score}</p>
              </div>
              <div className="text-right">
                <p className="text-[11px] font-bold uppercase text-slate-400">Time Left</p>
                <p
                  className={`font-mono text-2xl font-black ${
                    timeLeft <= 10 ? 'text-rose-400 animate-pulse' : 'text-yellow-300'
                  }`}
                >
                  {timeLeft}s
                </p>
              </div>
            </div>

            <div className="relative h-[380px] sm:h-[430px] w-full overflow-hidden rounded-2xl border border-white/15 bg-[#040711] select-none">
              {targets.map((t) => (
                <button
                  key={t.id}
                  type="button"
                  onPointerDown={() => handleTargetTap(t)}
                  style={{ left: `${t.x}%`, top: `${t.y}%`, transform: 'translate(-50%, -50%)' }}
                  className={`animate-pop-in absolute flex h-16 w-16 sm:h-[72px] sm:w-[72px] items-center justify-center rounded-full text-xs font-black shadow-xl active:scale-90 transition-transform ${
                    t.isRed
                      ? 'bg-gradient-to-br from-rose-500 to-red-600 text-white ring-4 ring-rose-500/30'
                      : 'bg-gradient-to-br from-emerald-400 to-green-500 text-slate-950 ring-4 ring-emerald-400/30'
                  }`}
                >
                  {t.isRed ? 'RED!' : '+1'}
                </button>
              ))}
            </div>
          </div>
        ) : phase === 'RESULT' ? (
          <div className="animate-pop-in py-8 text-center space-y-4">
            {hitRedEnd ? (
              <div className="inline-flex items-center gap-2 rounded-full bg-rose-500/20 px-4 py-1 text-xs font-black text-rose-300">
                <ShieldAlert className="h-4 w-4" /> YOU TAPPED RED! GAME OVER
              </div>
            ) : (
              <p className="text-xs font-black uppercase tracking-widest text-cyan-300">
                TIME&apos;S UP!
              </p>
            )}

            <p className="font-mono text-5xl font-black text-white">{score} Points</p>

            {finishData?.result?.reward ? (
              <div className="mx-auto max-w-md rounded-2xl border border-emerald-400/40 bg-emerald-500/15 p-5">
                <Gift className="mx-auto h-8 w-8 text-yellow-300" />
                <p className="mt-1 text-xl font-black text-emerald-200">
                  {finishData.result.reward.title}
                </p>
                {finishData.result.reward.coupon_code && (
                  <p className="mt-1.5 font-mono text-2xl font-black text-yellow-300">
                    {finishData.result.reward.coupon_code}
                  </p>
                )}
                <p className="mt-1 text-xs text-slate-300">
                  Show this claim code at the Fresh Bites stall to collect your Chikki!
                </p>
              </div>
            ) : (
              <p className="text-sm text-slate-300 max-w-md mx-auto">
                {finishData?.prize_message || 'Keep going — tap green targets fast!'}
              </p>
            )}

            <button
              onClick={() => (statusData?.has_playable_entry ? handleStart() : setShowPay(true))}
              className="inline-flex items-center gap-2 rounded-2xl bg-gradient-to-r from-orange-500 to-yellow-400 px-7 py-3.5 text-sm font-black text-slate-950 shadow-xl"
            >
              <RotateCcw className="h-4 w-4" />
              {statusData?.has_playable_entry ? 'Play Again' : 'Pay ₹5 & Play Again'}
            </button>
          </div>
        ) : (
          <div className="py-12 text-center space-y-5">
            <Target className="mx-auto h-12 w-12 text-emerald-400" />
            <div>
              <h2 className="text-xl font-black text-white">Ready to Test Your Reflexes?</h2>
              <p className="mt-1 text-xs sm:text-sm text-slate-300 max-w-md mx-auto">
                You have {statusData?.duration_seconds || 45} seconds. Tap every{' '}
                <strong className="text-emerald-400">GREEN</strong> circle (+1 pt). Touching even ONE{' '}
                <strong className="text-rose-400">RED</strong> circle ends the round!
              </p>
            </div>
            {statusData?.has_playable_entry ? (
              <button
                onClick={handleStart}
                disabled={busy}
                className="inline-flex items-center gap-2 rounded-2xl bg-gradient-to-r from-emerald-400 to-cyan-400 px-8 py-4 text-base font-black text-slate-950 shadow-xl hover:brightness-110"
              >
                <Play className="h-5 w-5 fill-current" />
                START GAME
              </button>
            ) : (
              <button
                onClick={() => setShowPay(true)}
                className="inline-flex items-center gap-2 rounded-2xl bg-gradient-to-r from-orange-500 to-yellow-400 px-8 py-4 text-sm font-black text-slate-950 shadow-xl"
              >
                Pay ₹5 & Unlock Don&apos;t Tap Red
              </button>
            )}
          </div>
        )}
      </div>

      <PaymentModal
        isOpen={showPay}
        gameType="DONT_TAP_RED"
        onClose={() => setShowPay(false)}
        onUnlocked={loadStatus}
      />
    </div>
  );
}
