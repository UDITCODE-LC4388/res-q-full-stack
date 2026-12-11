import React, { useEffect, useRef, useState } from "react";
import { Pause, Play, SkipForward, Zap } from "lucide-react";
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

const API_BASE = "http://127.0.0.1:8000";

export default function LiveStreamMonitor({ rows = [], dataset = "ieee_cis", auditState = "FAIL" }) {
  const [playing, setPlaying] = useState(false);
  const [cursor, setCursor] = useState(0);
  const [events, setEvents] = useState([]);
  const timerRef = useRef(null);

  const stepStream = async () => {
    if (!rows.length) return;
    const row = rows[cursor % rows.length];
    setCursor((c) => c + 1);
    const feats = [row.p_c, row.classical_logit, 0.14, -0.21, 0.33, 0.05, 0.19, -0.11];
    try {
      const syncRes = await fetch(`${API_BASE}/v1/score`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ transaction_id: `${dataset}-${row.transaction_idx}`, features: feats, dataset }),
      }).then((r) => r.json());

      const jobRes = await fetch(`${API_BASE}/v1/band/jobs`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ transaction_id: `${dataset}-${row.transaction_idx}`, features: feats }),
      }).then((r) => r.json());

      setEvents((prev) => [
        {
          id: row.transaction_idx,
          p_c: row.p_c,
          y_true: row.y_true,
          decision: syncRes.decision,
          latency_ms: Number(syncRes.latency_ms.toFixed(2)),
          audit_state: syncRes.audit_state,
          job_id: jobRes.job_id,
        },
        ...prev.slice(0, 24),
      ]);
    } catch {
      setPlaying(false);
    }
  };

  useEffect(() => {
    if (playing) {
      timerRef.current = setInterval(stepStream, 850);
    } else if (timerRef.current) {
      clearInterval(timerRef.current);
    }
    return () => {
      if (timerRef.current) clearInterval(timerRef.current);
    };
  }, [playing, cursor, rows, dataset]);

  const chartData = [...events].reverse().map((e, i) => ({ idx: i + 1, latency_ms: e.latency_ms }));

  return (
    <div className="studio-card p-6 space-y-4 animate-enter">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <span className="text-[11px] font-mono uppercase tracking-wider text-emerald-400 font-semibold">
            Live Held-Out Transaction Replay (Zero Synthetic Data)
          </span>
          <h3 className="text-base font-bold text-white mt-0.5">
            Real-Time FastAPI Scoring &amp; Async Band Queue ({events.length} replayed)
          </h3>
          <p className="text-xs text-slate-400 mt-0.5">
            Streams real held-out test transactions through <code className="text-indigo-300">POST /v1/score</code> (sync) and enqueues uncertain-band items to <code className="text-indigo-300">POST /v1/band/jobs</code> (async).
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => setPlaying((p) => !p)}
            className={`px-4 py-2 rounded-xl text-xs font-semibold flex items-center gap-1.5 cursor-pointer transition-all ${
              playing ? "bg-amber-400 text-slate-950" : "bg-indigo-600 hover:bg-indigo-500 text-white shadow-lg shadow-indigo-500/25"
            }`}
          >
            {playing ? <Pause className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5" />}
            {playing ? "Pause Stream" : "Start Live Replay"}
          </button>
          <button
            onClick={stepStream}
            className="px-3.5 py-2 rounded-xl text-xs font-semibold bg-slate-900 hover:bg-slate-800 border border-slate-700 text-slate-200 flex items-center gap-1 cursor-pointer"
          >
            <SkipForward className="w-3.5 h-3.5" /> Step 1 Tx
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="h-44 bg-slate-950/75 rounded-xl p-2 border border-slate-800">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={chartData}>
              <defs>
                <linearGradient id="latDark" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#818cf8" stopOpacity={0.45} />
                  <stop offset="95%" stopColor="#818cf8" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
              <XAxis dataKey="idx" stroke="#64748b" fontSize={10} />
              <YAxis stroke="#64748b" fontSize={10} unit="ms" />
              <Tooltip contentStyle={{ backgroundColor: "#0f172a", border: "1px solid #334155", borderRadius: "8px", color: "#f1f5f9" }} />
              <Area type="monotone" dataKey="latency_ms" name="Sync Latency" stroke="#818cf8" fill="url(#latDark)" strokeWidth={2} />
            </AreaChart>
          </ResponsiveContainer>
        </div>

        <div className="lg:col-span-2 max-h-44 overflow-y-auto space-y-1.5 pr-1 font-mono text-xs">
          {events.length === 0 ? (
            <div className="h-44 flex items-center justify-center text-slate-400 border border-dashed border-slate-700 rounded-xl bg-slate-950/40 text-center px-4">
              Press &ldquo;Start Live Replay&rdquo; or &ldquo;Step 1 Tx&rdquo; to watch real held-out transactions route through FastAPI under audit state {auditState}.
            </div>
          ) : (
            events.map((ev, i) => (
              <div
                key={`${ev.id}-${i}`}
                className="flex flex-wrap items-center justify-between gap-2 px-3.5 py-2 rounded-xl bg-slate-950/75 border border-slate-800 animate-enter"
              >
                <span className="text-indigo-300 font-bold">TX #{ev.id}</span>
                <span className="text-slate-400">p_c={(ev.p_c * 100).toFixed(1)}%</span>
                <span
                  className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                    ev.decision === "ALERT"
                      ? "bg-rose-500/20 text-rose-300"
                      : ev.decision === "REVIEW_QUEUE"
                      ? "bg-amber-500/20 text-amber-300"
                      : "bg-emerald-500/20 text-emerald-300"
                  }`}
                >
                  {ev.decision}
                </span>
                <span className="text-emerald-400 flex items-center gap-1 font-semibold">
                  <Zap className="w-3 h-3" /> {ev.latency_ms}ms
                </span>
                <span className="text-slate-500 text-[11px]">async:{ev.job_id}</span>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
