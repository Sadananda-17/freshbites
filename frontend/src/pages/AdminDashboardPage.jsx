import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  LayoutDashboard,
  Trophy,
  Ticket,
  PackagePlus,
  IndianRupee,
  Users,
  Settings,
  Download,
  LogOut,
  Flag,
  CheckCircle2,
  Trash2,
  Upload,
  Search,
  X,
} from 'lucide-react';
import { apiFetch, downloadAdminCsv, getAdminToken, setAdminToken } from '../api/client';

const TABS = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'scores', label: 'Scores & Games', icon: Trophy },
  { id: 'prizes', label: 'Coupons & Prizes', icon: Ticket },
  { id: 'stock', label: 'Stock & Restock', icon: PackagePlus },
  { id: 'sales', label: 'Sales & Profit', icon: IndianRupee },
  { id: 'players', label: 'Players & UPI', icon: Users },
  { id: 'settings', label: 'Settings & QR', icon: Settings },
];

export default function AdminDashboardPage() {
  const navigate = useNavigate();
  const [tab, setTab] = useState('overview');
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');

  // Overview
  const [overview, setOverview] = useState(null);

  // Scores
  const [scoreSubTab, setScoreSubTab] = useState('reaction');
  const [lbScores, setLbScores] = useState([]);
  const [spinLogs, setSpinLogs] = useState([]);
  const [redLogs, setRedLogs] = useState([]);

  // Prizes & Coupons
  const [redeemCode, setRedeemCode] = useState('');
  const [coupons, setCoupons] = useState([]);
  const [rewards, setRewards] = useState([]);

  // Stock Replenish
  const [cfg, setCfg] = useState(null);
  const [stockLogs, setStockLogs] = useState([]);
  const [replenishForm, setReplenishForm] = useState({
    item_type: 'CHIKKI_5',
    quantity: 10,
    notes: '',
  });

  // Sales & Profit
  const [ledgerData, setLedgerData] = useState({ results: [], summary: null });
  const [ledgerForm, setLedgerForm] = useState({
    category: 'TWISTER_SALES',
    quantity: 1,
    amount: '',
    description: '',
  });

  // Players & Payments
  const [players, setPlayers] = useState([]);
  const [playerSearch, setPlayerSearch] = useState('');
  const [payments, setPayments] = useState([]);
  const [selectedProfile, setSelectedProfile] = useState(null);

  // Settings
  const [prizes, setPrizes] = useState([]);
  const [qrFile, setQrFile] = useState(null);

  const ensureAuth = useCallback(async () => {
    if (!getAdminToken()) {
      navigate('/admin/login');
      return false;
    }
    try {
      await apiFetch('/admin/me/', { auth: 'admin' });
      return true;
    } catch {
      setAdminToken('');
      navigate('/admin/login');
      return false;
    }
  }, [navigate]);

  const loadTabData = useCallback(async () => {
    setError('');
    try {
      if (tab === 'overview') {
        const ov = await apiFetch('/admin/overview/', { auth: 'admin' });
        setOverview(ov);
      } else if (tab === 'scores') {
        if (scoreSubTab === 'reaction') {
          const res = await apiFetch('/admin/leaderboard-scores/', { auth: 'admin' });
          setLbScores(res.results || []);
        } else if (scoreSubTab === 'spins') {
          const res = await apiFetch('/admin/spins/', { auth: 'admin' });
          setSpinLogs(res.results || []);
        } else {
          const res = await apiFetch('/admin/red-attempts/', { auth: 'admin' });
          setRedLogs(res.results || []);
        }
      } else if (tab === 'prizes') {
        const [c, r] = await Promise.all([
          apiFetch('/admin/coupons/', { auth: 'admin' }),
          apiFetch('/admin/rewards/', { auth: 'admin' }),
        ]);
        setCoupons(c.results || []);
        setRewards(r.results || []);
      } else if (tab === 'stock') {
        const [c, ov, logs] = await Promise.all([
          apiFetch('/admin/config/', { auth: 'admin' }),
          apiFetch('/admin/overview/', { auth: 'admin' }),
          apiFetch('/admin/stock/logs/', { auth: 'admin' }),
        ]);
        setCfg(c);
        setOverview(ov);
        setStockLogs(logs.results || []);
      } else if (tab === 'sales') {
        const res = await apiFetch('/admin/ledger/', { auth: 'admin' });
        setLedgerData(res);
      } else if (tab === 'players') {
        const q = playerSearch ? `?search=${encodeURIComponent(playerSearch)}` : '';
        const [pl, py] = await Promise.all([
          apiFetch(`/admin/players/${q}`, { auth: 'admin' }),
          apiFetch('/admin/payments/', { auth: 'admin' }),
        ]);
        setPlayers(pl.results || []);
        setPayments(py.results || []);
      } else if (tab === 'settings') {
        const [c, p] = await Promise.all([
          apiFetch('/admin/config/', { auth: 'admin' }),
          apiFetch('/admin/spin-prizes/', { auth: 'admin' }),
        ]);
        setCfg(c);
        setPrizes(p);
      }
    } catch (err) {
      if (err.status === 401 || err.status === 403) {
        setAdminToken('');
        navigate('/admin/login');
      } else {
        setError(err.message);
      }
    }
  }, [tab, scoreSubTab, playerSearch, navigate]);

  useEffect(() => {
    ensureAuth().then((ok) => {
      if (ok) loadTabData();
    });
  }, [ensureAuth, loadTabData]);

  const flash = (msg) => {
    setNotice(msg);
    setTimeout(() => setNotice(''), 3500);
  };

  const handleToggleFlag = async (id) => {
    try {
      const res = await apiFetch(`/admin/leaderboard-scores/${id}/flag/`, {
        method: 'POST',
        auth: 'admin',
      });
      flash(res.detail);
      loadTabData();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleRedeemCoupon = async (e) => {
    e.preventDefault();
    setError('');
    try {
      const res = await apiFetch('/admin/coupons/redeem/', {
        method: 'POST',
        auth: 'admin',
        body: JSON.stringify({ code: redeemCode }),
      });
      flash(res.detail);
      setRedeemCode('');
      loadTabData();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleCollectReward = async (id) => {
    try {
      const res = await apiFetch(`/admin/rewards/${id}/collect/`, {
        method: 'POST',
        auth: 'admin',
      });
      flash(res.detail);
      loadTabData();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleReplenish = async (e) => {
    e.preventDefault();
    try {
      const res = await apiFetch('/admin/stock/replenish/', {
        method: 'POST',
        auth: 'admin',
        body: JSON.stringify(replenishForm),
      });
      flash(res.detail);
      setReplenishForm((prev) => ({ ...prev, notes: '' }));
      loadTabData();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleAddLedger = async (e) => {
    e.preventDefault();
    try {
      const res = await apiFetch('/admin/ledger/', {
        method: 'POST',
        auth: 'admin',
        body: JSON.stringify(ledgerForm),
      });
      flash(res.detail);
      setLedgerForm((prev) => ({ ...prev, amount: '', description: '', quantity: 1 }));
      loadTabData();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleDeleteLedger = async (id) => {
    try {
      await apiFetch(`/admin/ledger/${id}/`, { method: 'DELETE', auth: 'admin' });
      flash('Entry removed.');
      loadTabData();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleSaveConfig = async (e) => {
    e.preventDefault();
    try {
      const res = await apiFetch('/admin/config/', {
        method: 'PUT',
        auth: 'admin',
        body: JSON.stringify(cfg),
      });
      flash(res.detail);
    } catch (err) {
      setError(err.message);
    }
  };

  const handleUploadQr = async (e) => {
    e.preventDefault();
    if (!qrFile) return;
    const fd = new FormData();
    fd.append('qr_image', qrFile);
    try {
      const res = await apiFetch('/admin/config/qr/', {
        method: 'POST',
        auth: 'admin',
        body: fd,
      });
      setCfg((prev) => ({ ...prev, upi_qr_url: res.upi_qr_url }));
      setQrFile(null);
      flash(res.detail);
    } catch (err) {
      setError(err.message);
    }
  };

  const handleSavePrizes = async () => {
    try {
      const res = await apiFetch('/admin/spin-prizes/', {
        method: 'PUT',
        auth: 'admin',
        body: JSON.stringify({ prizes }),
      });
      flash(res.detail);
    } catch (err) {
      setError(err.message);
    }
  };

  const handleLogout = async () => {
    await apiFetch('/admin/logout/', { method: 'POST', auth: 'admin' }).catch(() => {});
    setAdminToken('');
    navigate('/admin/login');
  };

  return (
    <div className="mx-auto max-w-7xl px-4 py-6 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-xs font-bold uppercase tracking-widest text-cyan-400">
            FRESH BITES • Mukka Srinivas University
          </p>
          <h1 className="text-2xl font-black text-white">Event Control Dashboard</h1>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={() => downloadAdminCsv('/admin/export/registrations.csv', 'freshbites_players.csv')}
            className="inline-flex items-center gap-1.5 rounded-xl border border-white/15 bg-white/5 px-3 py-2 text-xs font-bold text-slate-200 hover:bg-white/10"
          >
            <Download className="h-3.5 w-3.5 text-emerald-400" /> Players CSV
          </button>
          <button
            onClick={() => downloadAdminCsv('/admin/export/scores.csv', 'freshbites_reaction_scores.csv')}
            className="inline-flex items-center gap-1.5 rounded-xl border border-white/15 bg-white/5 px-3 py-2 text-xs font-bold text-slate-200 hover:bg-white/10"
          >
            <Download className="h-3.5 w-3.5 text-yellow-400" /> Scores CSV
          </button>
          <button
            onClick={handleLogout}
            className="inline-flex items-center gap-1.5 rounded-xl border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs font-bold text-rose-200 hover:bg-rose-500/20"
          >
            <LogOut className="h-3.5 w-3.5" /> Logout
          </button>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex gap-1.5 overflow-x-auto pb-1">
        {TABS.map((t) => {
          const Icon = t.icon;
          return (
            <button
              key={t.id}
              onClick={() => setTab(t.id)}
              className={`inline-flex shrink-0 items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-bold transition ${
                tab === t.id
                  ? 'bg-gradient-to-r from-orange-500 to-amber-400 text-slate-950 shadow'
                  : 'border border-white/10 bg-white/5 text-slate-300 hover:bg-white/10'
              }`}
            >
              <Icon className="h-3.5 w-3.5" />
              {t.label}
            </button>
          );
        })}
      </div>

      {notice && (
        <div className="rounded-xl border border-emerald-500/40 bg-emerald-500/15 px-4 py-2.5 text-xs font-bold text-emerald-200">
          {notice}
        </div>
      )}
      {error && (
        <div className="rounded-xl border border-red-500/40 bg-red-500/15 px-4 py-2.5 text-xs font-bold text-red-200">
          {error}
        </div>
      )}

      {/* OVERVIEW */}
      {tab === 'overview' && overview && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="arcade-card rounded-2xl p-4">
            <p className="text-xs text-slate-400">Total Players</p>
            <p className="mt-1 text-3xl font-black text-white">{overview.players_total}</p>
            <p className="mt-1 text-[11px] text-slate-400">
              Payment Declarations: {overview.payments.total_declarations}
            </p>
          </div>
          <div className="arcade-card rounded-2xl p-4">
            <p className="text-xs text-slate-400">Game Collections (₹5/play)</p>
            <p className="mt-1 text-3xl font-black text-emerald-400">
              ₹{overview.payments.game_collections}
            </p>
            <p className="mt-1 text-[11px] text-slate-400">
              Total Entries: {overview.participation.total_entries}
            </p>
          </div>
          <div className="arcade-card rounded-2xl p-4">
            <p className="text-xs text-slate-400">FREE JUICE Milestone Counter</p>
            <p className="mt-1 text-3xl font-black text-pink-400">
              {overview.milestone.global_spin_counter}
            </p>
            <p className="mt-1 text-[11px] text-slate-400">
              Next milestone: #{overview.milestone.next_free_juice_spin} • Stock:{' '}
              {overview.milestone.free_juice_stock}
            </p>
          </div>
          <div className="arcade-card rounded-2xl p-4">
            <p className="text-xs text-slate-400">Chikki Inventory Remaining</p>
            <p className="mt-1 text-3xl font-black text-yellow-300">
              {overview.chikki_inventory.remaining.total} pcs
            </p>
            <p className="mt-1 text-[11px] text-slate-400">
              ₹20:{overview.chikki_inventory.remaining['20']} | ₹10:
              {overview.chikki_inventory.remaining['10']} | ₹5:
              {overview.chikki_inventory.remaining['5']}
            </p>
          </div>
          <div className="arcade-card rounded-2xl p-4">
            <p className="text-xs text-slate-400">Food Sales Entered</p>
            <p className="mt-1 text-2xl font-black text-cyan-300">
              ₹{overview.financials.food_sales}
            </p>
          </div>
          <div className="arcade-card rounded-2xl p-4">
            <p className="text-xs text-slate-400">Expenses Entered</p>
            <p className="mt-1 text-2xl font-black text-rose-300">
              ₹{overview.financials.total_expenses}
            </p>
          </div>
          <div className="arcade-card rounded-2xl p-4">
            <p className="text-xs text-slate-400">Estimated Net Profit</p>
            <p className="mt-1 text-2xl font-black text-emerald-300">
              ₹{overview.financials.estimated_net_profit}
            </p>
          </div>
          <div className="arcade-card rounded-2xl p-4">
            <p className="text-xs text-slate-400">Coupons Redeemed</p>
            <p className="mt-1 text-2xl font-black text-white">
              {overview.coupons.redeemed} / {overview.coupons.issued}
            </p>
          </div>
        </div>
      )}

      {/* SCORES & GAMES */}
      {tab === 'scores' && (
        <div className="arcade-card rounded-2xl p-5 space-y-4">
          <div className="flex gap-2">
            {[
              ['reaction', 'Game 1: Reaction Leaderboard'],
              ['spins', 'Game 2: Spin Results'],
              ['red', "Game 3: Don't Tap Red"],
            ].map(([k, label]) => (
              <button
                key={k}
                onClick={() => setScoreSubTab(k)}
                className={`rounded-lg px-3 py-1.5 text-xs font-bold ${
                  scoreSubTab === k ? 'bg-cyan-400 text-slate-950' : 'bg-white/5 text-slate-300'
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          {scoreSubTab === 'reaction' && (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-white/10 text-slate-400">
                  <tr>
                    <th className="py-2">Player</th>
                    <th className="py-2">Best Reaction</th>
                    <th className="py-2">Status</th>
                    <th className="py-2 text-right">Inspect</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/5">
                  {lbScores.map((s) => (
                    <tr key={s.id}>
                      <td className="py-2.5 text-white font-bold">
                        {s.display_name} ({s.player_code})
                      </td>
                      <td className="py-2.5 font-mono text-emerald-300 font-bold">
                        {s.best_reaction_ms} ms
                      </td>
                      <td className="py-2.5">
                        {s.is_flagged ? (
                          <span className="rounded-full bg-rose-500/20 px-2 py-0.5 text-rose-300 font-bold">
                            Flagged
                          </span>
                        ) : (
                          <span className="text-emerald-300">Official</span>
                        )}
                      </td>
                      <td className="py-2.5 text-right">
                        <button
                          onClick={() => handleToggleFlag(s.id)}
                          className="inline-flex items-center gap-1 rounded-lg border border-amber-400/30 bg-amber-400/10 px-2.5 py-1 text-amber-200 hover:bg-amber-400/20"
                        >
                          <Flag className="h-3 w-3" /> {s.is_flagged ? 'Unflag' : 'Flag Suspicious'}
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {scoreSubTab === 'spins' && (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-white/10 text-slate-400">
                  <tr>
                    <th className="py-2">Global #</th>
                    <th className="py-2">Player</th>
                    <th className="py-2">Offer Won</th>
                    <th className="py-2">Coupon</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/5">
                  {spinLogs.map((s) => (
                    <tr key={s.id}>
                      <td className="py-2 font-mono text-pink-300">#{s.global_spin_number || s.id}</td>
                      <td className="py-2 text-white">
                        {s.display_name} ({s.player_code})
                      </td>
                      <td className="py-2 text-slate-200">{s.prize_label}</td>
                      <td className="py-2 font-mono text-yellow-300">{s.coupon_code || '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {scoreSubTab === 'red' && (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-white/10 text-slate-400">
                  <tr>
                    <th className="py-2">Player</th>
                    <th className="py-2">Score</th>
                    <th className="py-2">Ended By</th>
                    <th className="py-2">Chikki Prize</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/5">
                  {redLogs.map((r) => (
                    <tr key={r.id}>
                      <td className="py-2 text-white">
                        {r.display_name} ({r.player_code})
                      </td>
                      <td className="py-2 font-mono font-bold text-emerald-300">{r.score} pts</td>
                      <td className="py-2">{r.hit_red ? 'Hit Red' : 'Timer Done'}</td>
                      <td className="py-2 text-yellow-300">
                        {r.reward ? `${r.reward.title} (${r.reward.coupon_code})` : 'None'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* COUPONS & PRIZES */}
      {tab === 'prizes' && (
        <div className="space-y-4">
          <form onSubmit={handleRedeemCoupon} className="arcade-card rounded-2xl p-5 flex flex-wrap items-end gap-3">
            <div className="flex-1 min-w-[220px]">
              <label className="block text-xs font-bold text-slate-300">
                Redeem Customer Coupon Code (Single-Use)
              </label>
              <input
                required
                value={redeemCode}
                onChange={(e) => setRedeemCode(e.target.value.toUpperCase())}
                placeholder="Enter e.g. FB-SP-XXXXXXX or FB-CH-XXXXXXX"
                className="mt-1 w-full rounded-xl border border-white/15 bg-slate-900 px-3.5 py-2.5 text-sm uppercase text-white"
              />
            </div>
            <button
              type="submit"
              className="rounded-xl bg-emerald-400 px-5 py-2.5 text-xs font-black text-slate-950"
            >
              Redeem Coupon
            </button>
          </form>

          <div className="grid gap-5 lg:grid-cols-2">
            <div className="arcade-card rounded-2xl p-5">
              <h2 className="text-sm font-black text-white mb-3">Prize Winners & Collection Status</h2>
              <div className="space-y-2 max-h-96 overflow-y-auto">
                {rewards.map((r) => (
                  <div
                    key={r.id}
                    className="flex items-center justify-between gap-3 rounded-xl border border-white/10 bg-black/30 p-3 text-xs"
                  >
                    <div>
                      <p className="font-bold text-white">
                        {r.title} • {r.display_name} ({r.player_code})
                      </p>
                      <p className="font-mono text-yellow-300">{r.coupon_code}</p>
                    </div>
                    {r.status === 'ISSUED' ? (
                      <button
                        onClick={() => handleCollectReward(r.id)}
                        className="inline-flex items-center gap-1 rounded-lg bg-emerald-400 px-3 py-1.5 font-black text-slate-950"
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" /> Mark Collected
                      </button>
                    ) : (
                      <span className="rounded-full bg-slate-700 px-2.5 py-1 font-bold text-slate-200">
                        {r.status}
                      </span>
                    )}
                  </div>
                ))}
              </div>
            </div>

            <div className="arcade-card rounded-2xl p-5">
              <h2 className="text-sm font-black text-white mb-3">All Issued Coupons</h2>
              <div className="space-y-2 max-h-96 overflow-y-auto">
                {coupons.map((c) => (
                  <div
                    key={c.code}
                    className="flex items-center justify-between rounded-xl border border-white/10 bg-black/30 px-3 py-2 text-xs"
                  >
                    <div>
                      <p className="font-mono font-bold text-yellow-300">{c.code}</p>
                      <p className="text-slate-300">
                        {c.title} • {c.display_name}
                      </p>
                    </div>
                    <span className="font-bold text-emerald-300">{c.status}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* STOCK & RESTOCK */}
      {tab === 'stock' && overview && cfg && (
        <div className="grid gap-6 lg:grid-cols-2">
          <div className="arcade-card rounded-2xl p-5 space-y-4">
            <h2 className="text-base font-black text-white">Replenish Chikki & Free Juice Stock</h2>
            <div className="grid grid-cols-2 gap-3 text-xs">
              <div className="rounded-xl bg-black/30 p-3">
                <p className="text-slate-400">₹20 Chikki</p>
                <p className="text-lg font-black text-yellow-300">
                  {overview.chikki_inventory.remaining['20']} left ({overview.chikki_inventory.distributed['20']} given)
                </p>
              </div>
              <div className="rounded-xl bg-black/30 p-3">
                <p className="text-slate-400">₹10 Chikki</p>
                <p className="text-lg font-black text-cyan-300">
                  {overview.chikki_inventory.remaining['10']} left ({overview.chikki_inventory.distributed['10']} given)
                </p>
              </div>
              <div className="rounded-xl bg-black/30 p-3">
                <p className="text-slate-400">₹5 Chikki</p>
                <p className="text-lg font-black text-emerald-300">
                  {overview.chikki_inventory.remaining['5']} left ({overview.chikki_inventory.distributed['5']} given)
                </p>
              </div>
              <div className="rounded-xl bg-black/30 p-3">
                <p className="text-slate-400">Free Juice Milestone</p>
                <p className="text-lg font-black text-pink-300">
                  {overview.milestone.free_juice_stock} left ({overview.milestone.free_juice_distributed} given)
                </p>
              </div>
            </div>

            <form onSubmit={handleReplenish} className="space-y-3 text-xs border-t border-white/10 pt-4">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="text-slate-300 font-semibold">Item</label>
                  <select
                    value={replenishForm.item_type}
                    onChange={(e) => setReplenishForm({ ...replenishForm, item_type: e.target.value })}
                    className="mt-1 w-full rounded-lg border border-white/15 bg-slate-900 px-3 py-2 text-white"
                  >
                    <option value="CHIKKI_20">₹20 Chikki</option>
                    <option value="CHIKKI_10">₹10 Chikki</option>
                    <option value="CHIKKI_5">₹5 Chikki</option>
                    <option value="FREE_JUICE">Free Juice Milestone Stock</option>
                  </select>
                </div>
                <div>
                  <label className="text-slate-300 font-semibold">Quantity to Add</label>
                  <input
                    type="number"
                    min="1"
                    required
                    value={replenishForm.quantity}
                    onChange={(e) => setReplenishForm({ ...replenishForm, quantity: Number(e.target.value) })}
                    className="mt-1 w-full rounded-lg border border-white/15 bg-slate-900 px-3 py-2 text-white"
                  />
                </div>
              </div>
              <input
                placeholder="Notes (e.g. Day 2 morning batch)"
                value={replenishForm.notes}
                onChange={(e) => setReplenishForm({ ...replenishForm, notes: e.target.value })}
                className="w-full rounded-lg border border-white/15 bg-slate-900 px-3 py-2 text-white"
              />
              <button
                type="submit"
                className="w-full rounded-xl bg-emerald-400 py-2.5 font-black text-slate-950"
              >
                + Add Stock Now
              </button>
            </form>
          </div>

          <div className="arcade-card rounded-2xl p-5">
            <h2 className="text-base font-black text-white mb-3">Stock Replenishment History</h2>
            <div className="space-y-2 max-h-96 overflow-y-auto text-xs">
              {stockLogs.map((l) => (
                <div key={l.id} className="rounded-xl border border-white/10 bg-black/30 p-3 flex justify-between">
                  <div>
                    <p className="font-bold text-white">
                      {l.item_label}: +{l.quantity_added}
                    </p>
                    <p className="text-slate-400">{l.notes || 'Added by admin'}</p>
                  </div>
                  <span className="font-mono text-emerald-300">Stock → {l.new_stock_level}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* SALES & PROFIT */}
      {tab === 'sales' && (
        <div className="space-y-6">
          {ledgerData.summary && (
            <div className="grid gap-4 sm:grid-cols-4">
              <div className="arcade-card rounded-2xl p-4">
                <p className="text-xs text-slate-400">Food Sales (Cash)</p>
                <p className="mt-1 text-2xl font-black text-cyan-300">
                  ₹{ledgerData.summary.food_sales_total}
                </p>
              </div>
              <div className="arcade-card rounded-2xl p-4">
                <p className="text-xs text-slate-400">Game Collections</p>
                <p className="mt-1 text-2xl font-black text-amber-300">
                  ₹{ledgerData.summary.game_collections}
                </p>
              </div>
              <div className="arcade-card rounded-2xl p-4">
                <p className="text-xs text-slate-400">Total Expenses</p>
                <p className="mt-1 text-2xl font-black text-rose-300">
                  ₹{ledgerData.summary.total_expenses}
                </p>
              </div>
              <div className="arcade-card rounded-2xl p-4">
                <p className="text-xs text-slate-400">Estimated Net Profit</p>
                <p className="mt-1 text-2xl font-black text-emerald-400">
                  ₹{ledgerData.summary.estimated_net_profit}
                </p>
              </div>
            </div>
          )}

          <div className="grid gap-6 lg:grid-cols-3">
            <form onSubmit={handleAddLedger} className="arcade-card rounded-2xl p-5 space-y-3 text-xs h-fit">
              <h2 className="text-base font-black text-white">Record Actual Sale or Expense</h2>
              <select
                value={ledgerForm.category}
                onChange={(e) => setLedgerForm({ ...ledgerForm, category: e.target.value })}
                className="w-full rounded-lg border border-white/15 bg-slate-900 px-3 py-2 text-white"
              >
                <option value="TWISTER_SALES">Sale: Twister Sales</option>
                <option value="JUICE_SALES">Sale: Juice Sales</option>
                <option value="COMBO_SALES">Sale: Combo Sales</option>
                <option value="PRIZE_EXPENSE">Expense: Prize Expenses</option>
                <option value="INVENTORY_PURCHASE">Expense: Inventory Purchases</option>
                <option value="OTHER_EXPENSE">Expense: Other Event Expenses</option>
              </select>
              <div className="grid grid-cols-2 gap-2">
                <input
                  type="number"
                  min="1"
                  placeholder="Qty"
                  value={ledgerForm.quantity}
                  onChange={(e) => setLedgerForm({ ...ledgerForm, quantity: Number(e.target.value) })}
                  className="rounded-lg border border-white/15 bg-slate-900 px-3 py-2 text-white"
                />
                <input
                  type="number"
                  step="0.01"
                  required
                  placeholder="Amount (₹)"
                  value={ledgerForm.amount}
                  onChange={(e) => setLedgerForm({ ...ledgerForm, amount: e.target.value })}
                  className="rounded-lg border border-white/15 bg-slate-900 px-3 py-2 text-white"
                />
              </div>
              <input
                placeholder="Note (e.g. Day 1 afternoon batch)"
                value={ledgerForm.description}
                onChange={(e) => setLedgerForm({ ...ledgerForm, description: e.target.value })}
                className="w-full rounded-lg border border-white/15 bg-slate-900 px-3 py-2 text-white"
              />
              <button type="submit" className="w-full rounded-xl bg-cyan-400 py-2.5 font-black text-slate-950">
                Save Record
              </button>
            </form>

            <div className="arcade-card rounded-2xl p-5 lg:col-span-2 overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-white/10 text-slate-400">
                  <tr>
                    <th className="py-2">Category</th>
                    <th className="py-2">Qty</th>
                    <th className="py-2">Amount</th>
                    <th className="py-2">Note</th>
                    <th className="py-2 text-right">Remove</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/5">
                  {ledgerData.results.map((e) => (
                    <tr key={e.id}>
                      <td className="py-2 font-bold text-white">{e.category_label}</td>
                      <td className="py-2">{e.quantity}</td>
                      <td
                        className={`py-2 font-mono font-bold ${
                          e.entry_type === 'SALE' ? 'text-emerald-300' : 'text-rose-300'
                        }`}
                      >
                        {e.entry_type === 'SALE' ? '+' : '-'}₹{e.amount}
                      </td>
                      <td className="py-2 text-slate-400">{e.description || '—'}</td>
                      <td className="py-2 text-right">
                        <button
                          onClick={() => handleDeleteLedger(e.id)}
                          className="text-rose-300 hover:text-rose-200"
                        >
                          <Trash2 className="h-3.5 w-3.5 inline" />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* PLAYERS & UPI DECLARATIONS */}
      {tab === 'players' && (
        <div className="grid gap-6 lg:grid-cols-2">
          <div className="arcade-card rounded-2xl p-5 space-y-3">
            <div className="relative">
              <Search className="absolute left-3 top-2.5 h-3.5 w-3.5 text-slate-400" />
              <input
                value={playerSearch}
                onChange={(e) => setPlayerSearch(e.target.value)}
                placeholder="Search display name or FB-ID..."
                className="w-full rounded-xl border border-white/15 bg-slate-900 pl-8 pr-3 py-2 text-xs text-white"
              />
            </div>
            <div className="space-y-2 max-h-[420px] overflow-y-auto text-xs">
              {players.map((p) => (
                <div
                  key={p.player_code}
                  className="flex items-center justify-between rounded-xl border border-white/10 bg-black/30 px-3 py-2"
                >
                  <div>
                    <p className="font-bold text-white">{p.display_name}</p>
                    <p className="font-mono text-yellow-300">{p.player_code}</p>
                  </div>
                  <button
                    onClick={async () => {
                      const prof = await apiFetch(`/admin/players/${p.player_code}/`, { auth: 'admin' });
                      setSelectedProfile(prof);
                    }}
                    className="rounded-lg border border-cyan-400/30 bg-cyan-400/10 px-2.5 py-1 font-bold text-cyan-200"
                  >
                    History
                  </button>
                </div>
              ))}
            </div>
          </div>

          <div className="arcade-card rounded-2xl p-5 space-y-3">
            <h2 className="text-sm font-black text-white">Recent Self-Declared Payments</h2>
            <div className="space-y-2 max-h-[420px] overflow-y-auto text-xs">
              {payments.map((p) => (
                <div
                  key={p.id}
                  className="flex items-center justify-between rounded-xl border border-white/10 bg-black/30 px-3 py-2"
                >
                  <div>
                    <p className="font-bold text-white">
                      {p.player.nickname || p.player.full_name} ({p.player.player_code})
                    </p>
                    <p className="text-slate-400">
                      {p.game_label} • ₹{p.amount} {p.upi_reference ? `• Ref: ${p.upi_reference}` : ''}
                    </p>
                  </div>
                  <span className="rounded-full bg-amber-500/20 px-2 py-0.5 font-bold text-amber-200">
                    {p.status}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* SETTINGS & QR */}
      {tab === 'settings' && cfg && (
        <div className="grid gap-6 lg:grid-cols-2">
          <div className="arcade-card rounded-2xl p-5 space-y-4">
            <h2 className="text-base font-black text-white">UPI QR & Game Configuration</h2>

            <form onSubmit={handleUploadQr} className="rounded-xl border border-white/10 bg-black/30 p-4 space-y-3">
              <p className="text-xs font-bold text-amber-300">Upload / Replace UPI QR Image</p>
              {cfg.upi_qr_url && (
                <img src={cfg.upi_qr_url} alt="Current QR" className="h-32 w-32 rounded-lg bg-white p-1 object-contain" />
              )}
              <input
                type="file"
                accept="image/*"
                onChange={(e) => setQrFile(e.target.files?.[0] || null)}
                className="block w-full text-xs text-slate-300"
              />
              <button
                type="submit"
                disabled={!qrFile}
                className="inline-flex items-center gap-1.5 rounded-xl bg-orange-500 px-4 py-2 text-xs font-black text-slate-950 disabled:opacity-50"
              >
                <Upload className="h-3.5 w-3.5" /> Upload QR
              </button>
            </form>

            <form onSubmit={handleSaveConfig} className="space-y-3 text-xs">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="text-slate-300 font-semibold">UPI ID</label>
                  <input
                    value={cfg.upi_id}
                    onChange={(e) => setCfg({ ...cfg, upi_id: e.target.value })}
                    className="mt-1 w-full rounded-lg border border-white/15 bg-slate-900 px-3 py-2 text-white"
                  />
                </div>
                <div>
                  <label className="text-slate-300 font-semibold">Don&apos;t Tap Red Secs</label>
                  <input
                    type="number"
                    value={cfg.dont_tap_red_duration_seconds}
                    onChange={(e) =>
                      setCfg({ ...cfg, dont_tap_red_duration_seconds: Number(e.target.value) })
                    }
                    className="mt-1 w-full rounded-lg border border-white/15 bg-slate-900 px-3 py-2 text-white"
                  />
                </div>
              </div>

              <div className="grid grid-cols-3 gap-3">
                <div>
                  <label className="text-slate-300 font-semibold">₹20 Chikki Min Score</label>
                  <input
                    type="number"
                    value={cfg.red_tier_20_min}
                    onChange={(e) => setCfg({ ...cfg, red_tier_20_min: Number(e.target.value) })}
                    className="mt-1 w-full rounded-lg border border-white/15 bg-slate-900 px-3 py-2 text-white"
                  />
                </div>
                <div>
                  <label className="text-slate-300 font-semibold">₹10 Chikki Min Score</label>
                  <input
                    type="number"
                    value={cfg.red_tier_10_min}
                    onChange={(e) => setCfg({ ...cfg, red_tier_10_min: Number(e.target.value) })}
                    className="mt-1 w-full rounded-lg border border-white/15 bg-slate-900 px-3 py-2 text-white"
                  />
                </div>
                <div>
                  <label className="text-slate-300 font-semibold">₹5 Chikki Min Score</label>
                  <input
                    type="number"
                    value={cfg.red_tier_5_min}
                    onChange={(e) => setCfg({ ...cfg, red_tier_5_min: Number(e.target.value) })}
                    className="mt-1 w-full rounded-lg border border-white/15 bg-slate-900 px-3 py-2 text-white"
                  />
                </div>
              </div>

              <div className="flex flex-wrap gap-4 pt-2">
                {[
                  ['is_event_active', 'Event Active'],
                  ['beat_timer_enabled', 'Game 1 Enabled'],
                  ['spin_win_enabled', 'Game 2 Enabled'],
                  ['dont_tap_red_enabled', 'Game 3 Enabled'],
                ].map(([field, label]) => (
                  <label key={field} className="inline-flex items-center gap-1.5 text-slate-200">
                    <input
                      type="checkbox"
                      checked={Boolean(cfg[field])}
                      onChange={(e) => setCfg({ ...cfg, [field]: e.target.checked })}
                    />
                    {label}
                  </label>
                ))}
              </div>

              <button type="submit" className="w-full rounded-xl bg-emerald-400 py-2.5 font-black text-slate-950">
                Save Configuration
              </button>
            </form>
          </div>

          <div className="arcade-card rounded-2xl p-5 space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-black text-white">Spin Wheel Segments</h2>
              <button
                onClick={handleSavePrizes}
                className="rounded-xl bg-cyan-400 px-4 py-1.5 text-xs font-black text-slate-950"
              >
                Save Wheel
              </button>
            </div>
            <div className="space-y-2.5 max-h-[520px] overflow-y-auto pr-1">
              {prizes.map((p, idx) => (
                <div key={p.slot_number} className="rounded-xl border border-white/10 bg-black/30 p-3 text-xs space-y-2">
                  <p className="font-bold text-amber-300">Slot {p.slot_number}</p>
                  <input
                    value={p.label}
                    onChange={(e) => {
                      const next = [...prizes];
                      next[idx] = { ...p, label: e.target.value };
                      setPrizes(next);
                    }}
                    className="w-full rounded border border-white/15 bg-slate-900 px-2 py-1 text-white"
                  />
                  <div className="grid grid-cols-3 gap-2">
                    <div>
                      <label className="text-[10px] text-slate-400">Weight</label>
                      <input
                        type="number"
                        value={p.probability_weight}
                        onChange={(e) => {
                          const next = [...prizes];
                          next[idx] = { ...p, probability_weight: Number(e.target.value) };
                          setPrizes(next);
                        }}
                        className="w-full rounded border border-white/15 bg-slate-900 px-2 py-1 text-white"
                      />
                    </div>
                    <div>
                      <label className="text-[10px] text-slate-400">Orig (₹)</label>
                      <input
                        type="number"
                        value={p.original_price || ''}
                        onChange={(e) => {
                          const next = [...prizes];
                          next[idx] = { ...p, original_price: e.target.value };
                          setPrizes(next);
                        }}
                        className="w-full rounded border border-white/15 bg-slate-900 px-2 py-1 text-white"
                      />
                    </div>
                    <div>
                      <label className="text-[10px] text-slate-400">Win Price (₹)</label>
                      <input
                        type="number"
                        value={p.combo_price || ''}
                        onChange={(e) => {
                          const next = [...prizes];
                          next[idx] = { ...p, combo_price: e.target.value };
                          setPrizes(next);
                        }}
                        className="w-full rounded border border-white/15 bg-slate-900 px-2 py-1 text-white"
                      />
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Player History Modal */}
      {selectedProfile && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 p-4">
          <div className="arcade-card relative w-full max-w-2xl rounded-2xl p-6 max-h-[85vh] overflow-y-auto">
            <button
              onClick={() => setSelectedProfile(null)}
              className="absolute right-4 top-4 rounded-lg p-1.5 text-slate-400 hover:bg-white/10"
            >
              <X className="h-5 w-5" />
            </button>
            <h3 className="text-xl font-black text-white">
              {selectedProfile.player.display_name} ({selectedProfile.player.player_code})
            </h3>
            <div className="mt-4 grid gap-3 sm:grid-cols-2 text-xs">
              <div className="rounded-xl bg-black/30 p-3">
                <p className="font-bold text-amber-300">Declarations ({selectedProfile.payments.length})</p>
                {selectedProfile.payments.map((p) => (
                  <p key={p.id} className="mt-1 text-slate-200">
                    {p.game_type} • ₹{p.amount} ({p.status})
                  </p>
                ))}
              </div>
              <div className="rounded-xl bg-black/30 p-3">
                <p className="font-bold text-cyan-300">Coupons ({selectedProfile.coupons.length})</p>
                {selectedProfile.coupons.map((c) => (
                  <p key={c.code} className="mt-1 text-slate-200">
                    {c.code} — {c.title} ({c.status})
                  </p>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
