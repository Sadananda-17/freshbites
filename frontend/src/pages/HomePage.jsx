import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Zap,
  Disc3,
  Target,
  Trophy,
  Sparkles,
  Ticket,
  ArrowRight,
  CheckCircle2,
  Copy,
  History,
  Gift,
} from 'lucide-react';
import { apiFetch } from '../api/client';
import { useArcade } from '../context/ArcadeContext';
import PaymentModal from '../components/PaymentModal';

export default function HomePage({ onOpenAuth }) {
  const { config, playerData, refreshPlayer } = useArcade();
  const navigate = useNavigate();
  const [payGame, setPayGame] = useState(null);
  const [topLeaders, setTopLeaders] = useState([]);
  const [copiedId, setCopiedId] = useState(false);

  useEffect(() => {
    apiFetch('/leaderboard/?page_size=5')
      .then((res) => setTopLeaders(res.results || []))
      .catch(() => {});
  }, [playerData?.stats?.reaction_attempts_count]);

  const player = playerData?.player;
  const entries = playerData?.entries || [];
  const coupons = playerData?.coupons || [];
  const rewards = playerData?.rewards || [];
  const recent = playerData?.recent_results || {};

  const getActiveEntry = (gameType) =>
    entries.find((e) => e.game_type === gameType && e.status !== 'COMPLETED' && e.remaining_attempts > 0);

  const handlePlayClick = (gameType, route) => {
    if (!player) {
      onOpenAuth();
      return;
    }
    if (getActiveEntry(gameType)) {
      navigate(route);
    } else {
      setPayGame(gameType);
    }
  };

  const copyPlayerId = () => {
    if (!player?.player_code) return;
    navigator.clipboard?.writeText(player.player_code);
    setCopiedId(true);
    setTimeout(() => setCopiedId(false), 1800);
  };

  const gamesCfg = config?.games || {};
  const chikkiTotal = config?.chikki_stock?.total ?? 35;

  const cards = [
    {
      id: 'BEAT_THE_TIMER',
      route: '/games/timer',
      title: 'Beat the Time',
      price: gamesCfg.BEAT_THE_TIMER?.price || '5.00',
      enabled: gamesCfg.BEAT_THE_TIMER?.enabled ?? true,
      badge: 'Reaction-Time Challenge',
      desc: 'Press START, wait for the bright GREEN signal, and tap instantly! Lowest millisecond score tops the 3-day leaderboard.',
      gradient: 'from-emerald-400 to-cyan-400',
      icon: Zap,
    },
    {
      id: 'SPIN_AND_WIN',
      route: '/games/spin',
      title: 'Spin It & Save It!',
      price: gamesCfg.SPIN_AND_WIN?.price || '5.00',
      enabled: gamesCfg.SPIN_AND_WIN?.enabled ?? true,
      badge: `8 Offers • #${gamesCfg.SPIN_AND_WIN?.next_free_juice_spin || 100} = FREE JUICE`,
      desc: 'Win instant Twister & Juice combo discounts up to ₹40 OFF! Every 100th spin wins a FREE JUICE milestone!',
      gradient: 'from-pink-500 to-orange-400',
      icon: Disc3,
    },
    {
      id: 'DONT_TAP_RED',
      route: '/games/red',
      title: "Don't Tap Red",
      price: gamesCfg.DONT_TAP_RED?.price || '5.00',
      enabled: gamesCfg.DONT_TAP_RED?.enabled ?? true,
      badge: `10s Turbo • ${chikkiTotal} Chikkis Left`,
      desc: '10-second blitz! Tap GREEN targets fast (+1 pt) and avoid RED targets (Game Over)! Score 60/80/90+ to win ₹5, ₹10 or ₹20 Chikki!',
      gradient: 'from-orange-500 to-yellow-400',
      icon: Target,
    },
  ];

  return (
    <div className="mx-auto max-w-6xl px-4 py-6 sm:py-10 space-y-8">
      {/* Hero / Welcome Banner */}
      <section className="relative overflow-hidden rounded-3xl border border-orange-500/25 bg-gradient-to-br from-[#131D3D] via-[#0B1124] to-[#060914] p-6 sm:p-10 text-center shadow-2xl">
        <div className="inline-flex items-center gap-2 rounded-full border border-orange-500/30 bg-orange-500/10 px-4 py-1 text-xs font-extrabold uppercase tracking-widest text-orange-300">
          <Sparkles className="h-3.5 w-3.5 text-yellow-400" />
          Mukka Srinivas University
        </div>

        <h1 className="mt-4 bg-gradient-to-r from-orange-400 via-yellow-300 to-emerald-400 bg-clip-text text-4xl font-black tracking-tight text-transparent sm:text-6xl">
          FRESH BITES
        </h1>
        <p className="mt-2 text-lg sm:text-2xl font-black tracking-[0.22em] text-white">
          PLAY • EAT • WIN
        </p>

        {config && !config.is_event_open && (
          <div className="mx-auto mt-4 max-w-md rounded-xl border border-amber-500/40 bg-amber-500/15 px-4 py-2 text-xs font-bold text-amber-200">
            {config.event_message}
          </div>
        )}

        {!player ? (
          <div className="mt-6 flex flex-col items-center gap-3">
            <button
              onClick={onOpenAuth}
              className="animate-pulse-glow inline-flex items-center gap-2 rounded-2xl bg-gradient-to-r from-orange-500 via-amber-400 to-yellow-400 px-8 py-4 text-base font-black text-slate-950 shadow-xl transition hover:scale-[1.02]"
            >
              Enter Display Name & Play
              <ArrowRight className="h-5 w-5" />
            </button>
            <p className="text-xs text-slate-400">
              Takes 3 seconds • Only nickname required • ₹5 per game attempt
            </p>
          </div>
        ) : (
          <div className="mx-auto mt-6 max-w-3xl rounded-2xl border border-emerald-500/30 bg-emerald-500/10 p-4 sm:p-5 text-left">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div>
                <p className="text-xs font-bold uppercase tracking-wider text-emerald-300">
                  Welcome to the Arena
                </p>
                <div className="mt-0.5 flex flex-wrap items-center gap-2.5">
                  <span className="text-xl sm:text-2xl font-black text-white">
                    {player.public_display_name}
                  </span>
                  <button
                    onClick={copyPlayerId}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-white/15 bg-black/40 px-2.5 py-1 text-xs font-mono font-bold text-yellow-300 hover:bg-black/60"
                  >
                    ID: {player.player_code}
                    <Copy className="h-3 w-3" />
                  </button>
                  {copiedId && <span className="text-xs text-emerald-300">Copied!</span>}
                </div>
              </div>
              <div className="flex flex-wrap items-center gap-4 text-xs">
                {playerData?.stats?.best_reaction_ms && (
                  <div className="rounded-xl bg-black/30 px-3 py-2 text-center">
                    <p className="text-slate-400">Best Reaction</p>
                    <p className="font-mono text-sm font-black text-emerald-300">
                      {playerData.stats.best_reaction_ms} ms (#{playerData.stats.current_rank})
                    </p>
                  </div>
                )}
                {playerData?.stats?.best_red_score != null && (
                  <div className="rounded-xl bg-black/30 px-3 py-2 text-center">
                    <p className="text-slate-400">Best Red Score</p>
                    <p className="font-mono text-sm font-black text-yellow-300">
                      {playerData.stats.best_red_score} pts
                    </p>
                  </div>
                )}
                <button
                  onClick={() => refreshPlayer()}
                  className="rounded-xl border border-white/15 bg-white/5 px-3 py-2 text-xs font-bold text-white hover:bg-white/10"
                >
                  Refresh
                </button>
              </div>
            </div>
          </div>
        )}
      </section>

      {/* Simple 3-Step Flow */}
      <section className="grid gap-3 sm:grid-cols-3 text-xs">
        {[
          ['1. Pick Your Nickname', 'Enter any fun display name — instant Player ID, zero spam.'],
          ['2. Scan UPI QR & Tap Paid', 'Pay ₹5 directly to Fresh Bites UPI & unlock your game instantly.'],
          ['3. Win Discounts & Chikki', 'Climb the reaction leaderboard, spin combo deals, or win Chikki!'],
        ].map(([title, desc]) => (
          <div key={title} className="arcade-card rounded-2xl px-4 py-3.5">
            <p className="font-black text-amber-300">{title}</p>
            <p className="mt-1 text-slate-300">{desc}</p>
          </div>
        ))}
      </section>

      {/* Three Game Cards */}
      <section className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
        {cards.map((game) => {
          const Icon = game.icon;
          const activeEntry = getActiveEntry(game.id);

          return (
            <div
              key={game.id}
              className="arcade-card arcade-card-hover rounded-2xl p-6 flex flex-col justify-between"
            >
              <div>
                <div className="flex items-center justify-between gap-2">
                  <div
                    className={`flex h-12 w-12 items-center justify-center rounded-xl bg-gradient-to-br ${game.gradient} text-slate-950 shadow-lg`}
                  >
                    <Icon className="h-6 w-6" />
                  </div>
                  <span className="rounded-full border border-amber-400/30 bg-amber-400/10 px-3 py-1 text-xs font-black text-amber-300">
                    Entry ₹{Number(game.price).toFixed(0)}
                  </span>
                </div>

                <h2 className="mt-4 text-xl font-black text-white">{game.title}</h2>
                <p className="mt-1 text-[11px] font-bold uppercase tracking-wider text-cyan-300">
                  {game.badge}
                </p>
                <p className="mt-2.5 text-sm leading-relaxed text-slate-300">{game.desc}</p>
              </div>

              <div className="mt-6 pt-4 border-t border-white/10">
                {!game.enabled ? (
                  <div className="rounded-xl bg-slate-800/80 py-2.5 text-center text-xs font-bold text-slate-400">
                    Temporarily Paused
                  </div>
                ) : activeEntry ? (
                  <button
                    onClick={() => navigate(game.route)}
                    className="flex w-full items-center justify-center gap-2 rounded-xl bg-emerald-400 py-3 text-sm font-black text-slate-950 shadow-lg hover:brightness-110"
                  >
                    <CheckCircle2 className="h-4 w-4" />
                    Play Now (Unlocked!)
                  </button>
                ) : (
                  <button
                    onClick={() => handlePlayClick(game.id, game.route)}
                    className={`flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r ${game.gradient} py-3 text-sm font-black text-slate-950 shadow-lg transition hover:brightness-110`}
                  >
                    {player ? `Pay ₹${Number(game.price).toFixed(0)} & Play` : 'Enter Name & Play'}
                    <ArrowRight className="h-4 w-4" />
                  </button>
                )}
              </div>
            </div>
          );
        })}
      </section>

      {/* Player Coupons, Rewards, Previous Results & Top Leaderboard */}
      <section className="grid gap-6 lg:grid-cols-2">
        {/* Game 1 Live Top 5 Leaderboard */}
        <div className="arcade-card rounded-2xl p-5">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Trophy className="h-5 w-5 text-yellow-400" />
              <h3 className="text-lg font-black text-white">Beat the Time — Top 5</h3>
            </div>
            <button
              onClick={() => navigate('/leaderboard')}
              className="text-xs font-bold text-orange-400 hover:text-orange-300"
            >
              Full Leaderboard →
            </button>
          </div>

          {topLeaders.length === 0 ? (
            <p className="mt-4 text-sm text-slate-400">
              No reaction times yet. Be the fastest tapper at Mukka Srinivas University!
            </p>
          ) : (
            <div className="mt-4 space-y-2">
              {topLeaders.map((row) => (
                <div
                  key={row.player_code}
                  className="flex items-center justify-between rounded-xl border border-white/10 bg-black/25 px-3.5 py-2.5 text-sm"
                >
                  <div className="flex items-center gap-3">
                    <span
                      className={`flex h-7 w-7 items-center justify-center rounded-lg text-xs font-black ${
                        row.rank === 1
                          ? 'bg-yellow-400 text-slate-950'
                          : row.rank === 2
                            ? 'bg-slate-300 text-slate-950'
                            : row.rank === 3
                              ? 'bg-amber-600 text-white'
                              : 'bg-white/10 text-slate-300'
                      }`}
                    >
                      #{row.rank}
                    </span>
                    <span className="font-bold text-white">{row.display_name}</span>
                  </div>
                  <span className="font-mono text-sm font-black text-emerald-300">
                    {row.reaction_ms} ms
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Coupons & Chikki Prize Claims */}
        <div className="arcade-card rounded-2xl p-5 space-y-4">
          <div className="flex items-center gap-2">
            <Ticket className="h-5 w-5 text-pink-400" />
            <h3 className="text-lg font-black text-white">My Coupons & Prize Claims</h3>
          </div>

          {!player ? (
            <p className="text-sm text-slate-400">
              Enter your display name to collect Spin discounts and Don&apos;t Tap Red Chikki prize codes.
            </p>
          ) : coupons.length === 0 && rewards.length === 0 ? (
            <p className="text-sm text-slate-400">
              No coupons or prizes yet. Spin the wheel or score 60+ in Don&apos;t Tap Red!
            </p>
          ) : (
            <div className="space-y-2.5 max-h-72 overflow-y-auto pr-1">
              {coupons.map((c) => (
                <div
                  key={c.code}
                  className="flex items-center justify-between gap-3 rounded-xl border border-pink-500/25 bg-pink-500/10 px-3.5 py-2.5"
                >
                  <div>
                    <p className="text-sm font-bold text-white">{c.title}</p>
                    <p className="font-mono text-xs font-black text-yellow-300">{c.code}</p>
                    {c.original_price && c.final_price != null && (
                      <p className="text-[11px] text-emerald-300">
                        Pay ₹{Number(c.final_price).toFixed(0)} instead of ₹{Number(c.original_price).toFixed(0)}
                      </p>
                    )}
                  </div>
                  <span
                    className={`rounded-full px-2.5 py-1 text-[11px] font-black uppercase ${
                      c.status === 'ACTIVE'
                        ? 'bg-emerald-500/20 text-emerald-300'
                        : 'bg-slate-700 text-slate-300'
                    }`}
                  >
                    {c.status === 'ACTIVE' ? 'Show at Stall' : c.status}
                  </span>
                </div>
              ))}
            </div>
          )}

          {/* Previous Results summary */}
          {player &&
            (recent.reaction_attempts?.length > 0 ||
              recent.spins?.length > 0 ||
              recent.dont_tap_red?.length > 0) && (
              <div className="border-t border-white/10 pt-3">
                <p className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-slate-400">
                  <History className="h-3.5 w-3.5" /> Recent Activity
                </p>
                <div className="mt-2 space-y-1 text-xs text-slate-300">
                  {(recent.reaction_attempts || []).slice(0, 2).map((r) => (
                    <p key={`t-${r.id}`}>
                      • Beat the Time:{' '}
                      {r.is_false_start ? (
                        <span className="text-rose-300 font-bold">False Start</span>
                      ) : (
                        <span className="text-emerald-300 font-bold">{r.reaction_time_ms} ms</span>
                      )}
                    </p>
                  ))}
                  {(recent.dont_tap_red || []).slice(0, 2).map((d) => (
                    <p key={`r-${d.id}`}>
                      • Don&apos;t Tap Red:{' '}
                      <span className="text-yellow-300 font-bold">{d.score} pts</span>
                    </p>
                  ))}
                  {(recent.spins || []).slice(0, 2).map((s) => (
                    <p key={`s-${s.id}`}>
                      • Spin: <span className="text-pink-300 font-bold">{s.prize_label}</span>
                    </p>
                  ))}
                </div>
              </div>
            )}
        </div>
      </section>

      <PaymentModal
        isOpen={Boolean(payGame)}
        gameType={payGame}
        onClose={() => setPayGame(null)}
        onUnlocked={() => {
          if (payGame === 'BEAT_THE_TIMER') navigate('/games/timer');
          if (payGame === 'SPIN_AND_WIN') navigate('/games/spin');
          if (payGame === 'DONT_TAP_RED') navigate('/games/red');
        }}
      />
    </div>
  );
}
