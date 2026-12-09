import { useState } from 'react';
import { X, QrCode, Copy, Smartphone, CheckCircle2, Info } from 'lucide-react';
import { apiFetch } from '../api/client';
import { useArcade } from '../context/ArcadeContext';

const GAME_TITLES = {
  BEAT_THE_TIMER: 'Beat the Time',
  SPIN_AND_WIN: 'Spin It & Save It!',
  DONT_TAP_RED: "Don't Tap Red",
};

export default function PaymentModal({ isOpen, gameType, onClose, onUnlocked }) {
  const { config, refreshPlayer } = useArcade();
  const [upiRef, setUpiRef] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [copiedUpi, setCopiedUpi] = useState(false);
  const [error, setError] = useState('');

  if (!isOpen || !gameType) return null;

  const gameCfg = config?.games?.[gameType] || {};
  const upi = config?.upi || {};
  const amountStr = Number(gameCfg.price || 5).toFixed(2);

  const upiPayLink = upi.upi_id
    ? `upi://pay?pa=${encodeURIComponent(upi.upi_id)}&pn=${encodeURIComponent(upi.display_name || 'FRESH BITES')}&am=${amountStr}&cu=INR&tn=${encodeURIComponent(GAME_TITLES[gameType] || 'Fresh Bites')}`
    : '';

  const handleCopyUpi = () => {
    if (!upi.upi_id) return;
    navigator.clipboard?.writeText(upi.upi_id);
    setCopiedUpi(true);
    setTimeout(() => setCopiedUpi(false), 1800);
  };

  const handleDeclarePaid = async (e) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      await apiFetch('/payments/declare/', {
        method: 'POST',
        auth: 'player',
        body: JSON.stringify({
          game_type: gameType,
          upi_reference: upiRef.trim(),
        }),
      });
      setUpiRef('');
      await refreshPlayer();
      if (onUnlocked) onUnlocked();
      onClose();
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 p-4 backdrop-blur-sm overflow-y-auto">
      <div className="arcade-card animate-pop-in relative w-full max-w-md rounded-2xl p-6 my-auto">
        <button
          onClick={onClose}
          className="absolute right-4 top-4 rounded-lg p-1.5 text-slate-400 hover:bg-white/10 hover:text-white"
        >
          <X className="h-5 w-5" />
        </button>

        <p className="text-xs font-bold uppercase tracking-widest text-amber-400">
          Instant UPI Entry • ₹{Number(amountStr).toFixed(0)}
        </p>
        <h2 className="mt-1 text-xl font-black text-white">{GAME_TITLES[gameType]}</h2>

        <div className="mt-4 rounded-2xl border border-orange-500/30 bg-slate-900/95 p-4 text-center">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">
            Scan & Pay Entry Fee
          </p>
          <p className="mt-0.5 text-3xl font-black text-yellow-400">
            ₹{Number(amountStr).toFixed(0)}
          </p>

          <div className="mx-auto mt-3 flex h-56 w-56 items-center justify-center overflow-hidden rounded-xl border border-white/15 bg-white p-1.5 shadow-lg">
            {upi.qr_image_url ? (
              <img
                src={upi.qr_image_url}
                alt="Fresh Bites UPI QR"
                className="h-full w-full object-contain"
              />
            ) : (
              <div className="flex flex-col items-center justify-center text-slate-600">
                <QrCode className="h-14 w-14 mb-2" />
                <span className="text-[11px] font-bold px-2">UPI QR loading...</span>
              </div>
            )}
          </div>

          <p className="mt-2.5 text-xs font-bold text-white">{upi.display_name || 'FRESH BITES'}</p>
          {upi.upi_id && (
            <div className="mt-1.5 flex items-center justify-center gap-2">
              <span className="text-xs font-mono text-cyan-300 select-all">{upi.upi_id}</span>
              <button
                type="button"
                onClick={handleCopyUpi}
                className="inline-flex items-center gap-1 rounded-md border border-white/15 bg-white/10 px-2 py-0.5 text-[11px] font-bold text-white hover:bg-white/20"
              >
                <Copy className="h-3 w-3" /> {copiedUpi ? 'Copied' : 'Copy'}
              </button>
            </div>
          )}

          {upiPayLink && (
            <a
              href={upiPayLink}
              className="mt-3 inline-flex items-center justify-center gap-1.5 rounded-xl border border-cyan-400/40 bg-cyan-400/15 px-4 py-2 text-xs font-black text-cyan-200 hover:bg-cyan-400/25"
            >
              <Smartphone className="h-3.5 w-3.5" />
              Open GPay / PhonePe / Paytm
            </a>
          )}
        </div>

        <form onSubmit={handleDeclarePaid} className="mt-4 space-y-3">
          {error && (
            <div className="rounded-xl border border-red-500/40 bg-red-500/10 px-3 py-2 text-xs text-red-200">
              {error}
            </div>
          )}

          <div>
            <label className="block text-xs font-semibold text-slate-300">
              UPI Ref / Last 4 Digits <span className="text-slate-500">(optional)</span>
            </label>
            <input
              type="text"
              value={upiRef}
              onChange={(e) => setUpiRef(e.target.value)}
              placeholder="Optional transaction ref"
              className="mt-1 w-full rounded-xl border border-white/15 bg-slate-900/90 px-3.5 py-2 text-sm uppercase text-white placeholder-slate-500 focus:border-orange-500 focus:outline-none"
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-emerald-400 to-cyan-400 py-3.5 text-sm font-black text-slate-950 shadow-xl hover:brightness-110 disabled:opacity-60"
          >
            <CheckCircle2 className="h-4 w-4" />
            {submitting ? 'Unlocking Game...' : "I'VE PAID – START GAME"}
          </button>

          <p className="flex items-start gap-1.5 text-[11px] leading-snug text-slate-400">
            <Info className="h-3.5 w-3.5 shrink-0 mt-0.5 text-cyan-400" />
            <span>
              Tapping this button records your self-declared ₹{Number(amountStr).toFixed(0)} UPI payment
              and unlocks 1 game attempt immediately. Static UPI QR does not auto-confirm with the bank.
            </span>
          </p>
        </form>
      </div>
    </div>
  );
}
