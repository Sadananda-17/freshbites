import { useCallback, useEffect, useState } from 'react';
import { Disc3, Sparkles, Ticket, AlertCircle } from 'lucide-react';
import { apiFetch } from '../api/client';
import { useArcade } from '../context/ArcadeContext';
import PaymentModal from '../components/PaymentModal';

const SLICE_COLORS = [
  '#FF6B00',
  '#1D4ED8',
  '#FFD600',
  '#7C3AED',
  '#EC4899',
  '#0891B2',
  '#10B981',
  '#334155',
];

const SHORT_WHEEL_LABELS = [
  '1 JUICE ₹20',
  '1T+1J ₹60',
  '2T+1J ₹120',
  '2 JUICE ₹50',
  '3 TWIST ₹140',
  '2T+2J ₹150',
  'FREE JUICE!',
  'BETTER LUCK',
];

function polarToCartesian(cx, cy, r, angleDeg) {
  const rad = ((angleDeg - 90) * Math.PI) / 180;
  return { x: cx + r * Math.cos(rad), y: cy + r * Math.sin(rad) };
}

function describeArcSlice(cx, cy, r, startAngle, endAngle) {
  const start = polarToCartesian(cx, cy, r, endAngle);
  const end = polarToCartesian(cx, cy, r, startAngle);
  const largeArc = endAngle - startAngle <= 180 ? '0' : '1';
  return `M ${cx} ${cy} L ${start.x} ${start.y} A ${r} ${r} 0 ${largeArc} 0 ${end.x} ${end.y} Z`;
}

export default function SpinGamePage({ onOpenAuth }) {
  const { config, playerData, refreshPlayer } = useArcade();
  const [statusData, setStatusData] = useState(null);
  const [rotation, setRotation] = useState(0);
  const [spinning, setSpinning] = useState(false);
  const [spinResult, setSpinResult] = useState(null);
  const [error, setError] = useState('');
  const [showPay, setShowPay] = useState(false);

  const loadStatus = useCallback(async () => {
    if (!playerData?.player) return;
    try {
      const res = await apiFetch('/games/spin/status/', { auth: 'player' });
      setStatusData(res);
    } catch (err) {
      setError(err.message);
    }
  }, [playerData?.player]);

  useEffect(() => {
    loadStatus();
  }, [loadStatus]);

  const slots = statusData?.slots?.length ? statusData.slots : config?.spin_slots || [];

  const handleSpin = async () => {
    if (spinning) return;
    setError('');
    setSpinResult(null);
    setSpinning(true);
    try {
      const res = await apiFetch('/games/spin/play/', {
        method: 'POST',
        auth: 'player',
      });
      const result = res.result;
      const slotIdx = Math.max(0, (result.slot_number || 1) - 1);
      const sliceAngle = 360 / 8;
      const targetCenter = slotIdx * sliceAngle + sliceAngle / 2;
      const desiredMod = (360 - targetCenter) % 360;
      const currentMod = rotation % 360;
      const delta = (desiredMod - currentMod + 360) % 360;
      const finalRotation = rotation + 360 * 6 + delta;

      setRotation(finalRotation);
      setTimeout(() => {
        setSpinning(false);
        setSpinResult(result);
        loadStatus();
        refreshPlayer();
      }, 4200);
    } catch (err) {
      setSpinning(false);
      setError(err.message);
    }
  };

  if (!playerData?.player) {
    return (
      <div className="mx-auto max-w-lg px-4 py-12 text-center">
        <div className="arcade-card rounded-2xl p-8">
          <h1 className="text-2xl font-black text-white">Spin It & Save It!</h1>
          <p className="mt-2 text-sm text-slate-300">Enter your display name first to spin.</p>
          <button
            onClick={onOpenAuth}
            className="mt-5 rounded-xl bg-gradient-to-r from-pink-500 to-orange-400 px-6 py-3 text-sm font-black text-slate-950"
          >
            Enter Display Name
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-5xl px-4 py-8 space-y-6">
      <div className="text-center">
        <p className="text-xs font-bold uppercase tracking-widest text-pink-400">
          Global Spin #{statusData?.global_spin_counter ?? 0} • Next FREE JUICE Milestone at Spin #
          {statusData?.next_free_juice_spin ?? 100}
        </p>
        <h1 className="mt-1 text-3xl sm:text-4xl font-black text-white">Spin It & Save It!</h1>
      </div>

      {error && (
        <div className="flex items-center gap-2 rounded-xl border border-red-500/40 bg-red-500/10 p-3.5 text-xs text-red-200">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-2 items-start">
        {/* SVG Wheel */}
        <div className="arcade-card rounded-3xl p-6 flex flex-col items-center">
          <div className="relative w-72 h-72 sm:w-84 sm:h-84">
            <div className="absolute -top-3 left-1/2 z-20 -translate-x-1/2">
              <div className="h-0 w-0 border-x-[13px] border-t-[24px] border-x-transparent border-t-yellow-400 drop-shadow-lg" />
            </div>

            <div
              className="h-full w-full rounded-full border-4 border-yellow-400/90 shadow-2xl overflow-hidden"
              style={{
                transform: `rotate(${rotation}deg)`,
                transition: spinning ? 'transform 4.1s cubic-bezier(0.12, 0.85, 0.18, 1)' : 'none',
              }}
            >
              <svg viewBox="0 0 320 320" className="h-full w-full">
                {Array.from({ length: 8 }).map((_, i) => {
                  const startAngle = i * 45;
                  const endAngle = (i + 1) * 45;
                  const midAngle = startAngle + 22.5;
                  const labelPos = polarToCartesian(160, 160, 102, midAngle);
                  const isLight = SLICE_COLORS[i] === '#FFD600' || SLICE_COLORS[i] === '#10B981';

                  return (
                    <g key={i}>
                      <path
                        d={describeArcSlice(160, 160, 158, startAngle, endAngle)}
                        fill={SLICE_COLORS[i]}
                        stroke="#060914"
                        strokeWidth="2.5"
                      />
                      <text
                        x={labelPos.x}
                        y={labelPos.y}
                        fill={isLight ? '#060914' : '#FFFFFF'}
                        fontSize="10.5"
                        fontWeight="900"
                        textAnchor="middle"
                        dominantBaseline="middle"
                        transform={`rotate(${midAngle}, ${labelPos.x}, ${labelPos.y})`}
                      >
                        {SHORT_WHEEL_LABELS[i]}
                      </text>
                    </g>
                  );
                })}
                <circle cx="160" cy="160" r="24" fill="#060914" stroke="#FFD600" strokeWidth="4" />
                <text
                  x="160"
                  y="161"
                  fill="#FFD600"
                  fontSize="11"
                  fontWeight="900"
                  textAnchor="middle"
                  dominantBaseline="middle"
                >
                  FB
                </text>
              </svg>
            </div>
          </div>

          <div className="mt-6 w-full max-w-xs">
            {statusData?.has_playable_entry ? (
              <button
                onClick={handleSpin}
                disabled={spinning}
                className="flex w-full items-center justify-center gap-2 rounded-2xl bg-gradient-to-r from-pink-500 via-orange-500 to-yellow-400 py-4 text-base font-black text-slate-950 shadow-xl hover:brightness-110 disabled:opacity-60"
              >
                <Disc3 className={`h-5 w-5 ${spinning ? 'animate-spin' : ''}`} />
                {spinning ? 'Spinning...' : 'SPIN NOW!'}
              </button>
            ) : (
              <button
                onClick={() => setShowPay(true)}
                className="w-full rounded-2xl bg-gradient-to-r from-orange-500 to-yellow-400 py-4 text-sm font-black text-slate-950 shadow-lg"
              >
                Pay ₹5 & Spin Wheel
              </button>
            )}
          </div>
        </div>

        {/* Exciting Result Screen + All 8 Offers */}
        <div className="space-y-4">
          {spinResult && (
            <div
              className={`arcade-card animate-pop-in rounded-3xl p-6 border-2 ${
                spinResult.is_win ? 'border-emerald-400/70' : 'border-amber-400/40'
              }`}
            >
              <div className="flex items-center gap-2 text-xs font-black uppercase tracking-wider text-yellow-300">
                <Sparkles className="h-4 w-4" />
                {spinResult.is_milestone_win
                  ? '100th SPIN MILESTONE WINNER!'
                  : spinResult.is_win
                    ? 'YOU WON A FRESH BITES DEAL!'
                    : 'SPIN RESULT'}
              </div>
              <p className="mt-2 text-2xl font-black text-white">{spinResult.prize_label}</p>

              {spinResult.original_price && spinResult.winning_price != null && (
                <div className="mt-4 grid grid-cols-3 gap-2 rounded-2xl bg-black/40 p-3 text-center">
                  <div>
                    <p className="text-[11px] text-slate-400">Original</p>
                    <p className="text-base font-bold text-slate-300 line-through">
                      ₹{Number(spinResult.original_price).toFixed(0)}
                    </p>
                  </div>
                  <div>
                    <p className="text-[11px] text-emerald-300">You Pay</p>
                    <p className="text-xl font-black text-emerald-400">
                      ₹{Number(spinResult.winning_price).toFixed(0)}
                    </p>
                  </div>
                  <div>
                    <p className="text-[11px] text-yellow-300">You Save</p>
                    <p className="text-xl font-black text-yellow-300">
                      ₹{Number(spinResult.savings || 0).toFixed(0)}
                    </p>
                  </div>
                </div>
              )}

              {spinResult.coupon && (
                <div className="mt-4 rounded-xl border border-emerald-400/40 bg-emerald-500/15 p-3.5 text-center">
                  <p className="text-xs text-emerald-200">Show this coupon at the Fresh Bites stall:</p>
                  <p className="mt-1 font-mono text-2xl font-black tracking-wider text-yellow-300">
                    {spinResult.coupon.code}
                  </p>
                </div>
              )}

              {spinResult.milestone_unavailable_note && (
                <p className="mt-3 text-xs text-amber-300">{spinResult.milestone_unavailable_note}</p>
              )}
            </div>
          )}

          <div className="arcade-card rounded-2xl p-5">
            <h2 className="text-sm font-black uppercase tracking-wider text-slate-200">
              All 8 Wheel Segments
            </h2>
            <div className="mt-3 space-y-2">
              {slots.map((s) => (
                <div
                  key={s.slot_number}
                  className="flex items-center justify-between gap-2 rounded-xl border border-white/10 bg-black/25 px-3 py-2 text-xs"
                >
                  <div>
                    <span className="font-black text-amber-300 mr-1.5">#{s.slot_number}</span>
                    <span className="text-slate-100 font-semibold">{s.label}</span>
                  </div>
                  {s.is_milestone_only && (
                    <span className="shrink-0 rounded-full bg-emerald-500/20 px-2 py-0.5 text-[10px] font-black text-emerald-300">
                      {statusData?.free_juice_stock > 0 ? 'Every 100th Spin' : 'Stock Out'}
                    </span>
                  )}
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {statusData?.history?.length > 0 && (
        <div className="arcade-card rounded-2xl p-5">
          <h2 className="flex items-center gap-2 text-base font-black text-white">
            <Ticket className="h-4 w-4 text-pink-400" /> Your Spin History
          </h2>
          <div className="mt-3 grid gap-2.5 sm:grid-cols-2">
            {statusData.history.map((h) => (
              <div
                key={h.id}
                className="flex items-center justify-between rounded-xl border border-white/10 bg-black/25 px-3.5 py-2.5 text-xs"
              >
                <div>
                  <p className="font-bold text-white">{h.prize_label}</p>
                  <p className="text-slate-400">
                    Spin #{h.global_spin_number} • {new Date(h.spun_at).toLocaleTimeString()}
                  </p>
                </div>
                {h.coupon && (
                  <span className="font-mono font-black text-yellow-300">{h.coupon.code}</span>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      <PaymentModal
        isOpen={showPay}
        gameType="SPIN_AND_WIN"
        onClose={() => setShowPay(false)}
        onUnlocked={loadStatus}
      />
    </div>
  );
}
