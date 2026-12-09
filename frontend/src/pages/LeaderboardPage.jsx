import { useCallback, useEffect, useState } from 'react';
import { Trophy, RefreshCw, ChevronLeft, ChevronRight } from 'lucide-react';
import { apiFetch } from '../api/client';

export default function LeaderboardPage() {
  const [data, setData] = useState({ count: 0, results: [], my_standing: null });
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [lastUpdated, setLastUpdated] = useState(null);

  const loadLeaderboard = useCallback(async (targetPage = page) => {
    try {
      const res = await apiFetch(`/leaderboard/?page=${targetPage}&page_size=25`, {
        auth: 'optional-player',
      });
      setData(res);
      setLastUpdated(new Date().toLocaleTimeString());
    } catch {
      // ignore transient error
    } finally {
      setLoading(false);
    }
  }, [page]);

  useEffect(() => {
    loadLeaderboard(page);
    const interval = setInterval(() => {
      if (document.visibilityState === 'visible') {
        loadLeaderboard(page);
      }
    }, 8000);
    return () => clearInterval(interval);
  }, [page, loadLeaderboard]);

  const totalPages = Math.max(1, Math.ceil((data.count || 0) / 25));

  return (
    <div className="mx-auto max-w-4xl px-4 py-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-xs font-bold uppercase tracking-widest text-emerald-400">
            Beat the Time • Lowest Reaction Time Wins
          </p>
          <h1 className="mt-1 flex items-center gap-2 text-2xl sm:text-3xl font-black text-white">
            <Trophy className="h-7 w-7 text-yellow-400" /> Reaction Leaderboard
          </h1>
        </div>

        <button
          onClick={() => loadLeaderboard(page)}
          className="inline-flex items-center gap-1.5 rounded-xl border border-white/15 bg-white/5 px-3.5 py-2 text-xs font-bold text-slate-200 hover:bg-white/10"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh {lastUpdated ? `• ${lastUpdated}` : ''}
        </button>
      </div>

      {data.my_standing && (
        <div className="mt-5 rounded-2xl border border-emerald-500/40 bg-emerald-500/15 p-4 flex flex-wrap items-center justify-between gap-4">
          <div>
            <p className="text-xs font-bold uppercase text-emerald-300">Your Best Standing</p>
            <p className="text-lg font-black text-white">
              Rank #{data.my_standing.rank} • {data.my_standing.display_name}
            </p>
          </div>
          <p className="font-mono text-2xl font-black text-yellow-300">
            {data.my_standing.reaction_ms} ms
          </p>
        </div>
      )}

      <div className="arcade-card mt-5 overflow-hidden rounded-2xl">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-white/10 bg-black/30 text-xs uppercase tracking-wider text-slate-400">
              <tr>
                <th className="px-4 py-3">Rank</th>
                <th className="px-4 py-3">Player</th>
                <th className="px-4 py-3 text-right">Reaction Time</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/5">
              {loading ? (
                <tr>
                  <td colSpan={3} className="px-4 py-8 text-center text-slate-400">
                    Loading live rankings...
                  </td>
                </tr>
              ) : data.results.length === 0 ? (
                <tr>
                  <td colSpan={3} className="px-4 py-8 text-center text-slate-400">
                    No reaction times recorded yet. Play Beat the Time to claim #1!
                  </td>
                </tr>
              ) : (
                data.results.map((row) => (
                  <tr key={row.player_code} className="hover:bg-white/[0.03]">
                    <td className="px-4 py-3 font-black">
                      <span
                        className={`inline-flex h-7 w-7 items-center justify-center rounded-lg text-xs ${
                          row.rank === 1
                            ? 'bg-yellow-400 text-slate-950'
                            : row.rank === 2
                              ? 'bg-slate-300 text-slate-950'
                              : row.rank === 3
                                ? 'bg-amber-600 text-white'
                                : 'bg-white/10 text-slate-200'
                        }`}
                      >
                        {row.rank}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <p className="font-bold text-white">{row.display_name}</p>
                      <p className="text-[11px] font-mono text-slate-400">{row.player_code}</p>
                    </td>
                    <td className="px-4 py-3 text-right font-mono font-black text-emerald-300">
                      {row.reaction_ms} ms
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        <div className="flex items-center justify-between border-t border-white/10 px-4 py-3 text-xs text-slate-400">
          <span>
            Page {page} of {totalPages} ({data.count} players ranked)
          </span>
          <div className="flex items-center gap-2">
            <button
              disabled={page <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              className="rounded-lg border border-white/10 p-1.5 hover:bg-white/10 disabled:opacity-40"
            >
              <ChevronLeft className="h-4 w-4" />
            </button>
            <button
              disabled={page >= totalPages}
              onClick={() => setPage((p) => p + 1)}
              className="rounded-lg border border-white/10 p-1.5 hover:bg-white/10 disabled:opacity-40"
            >
              <ChevronRight className="h-4 w-4" />
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
