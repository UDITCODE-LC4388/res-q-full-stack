import React, { useMemo, useState } from "react";
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

export default function CostROISimulator({ rows = [] }) {
  const [threshold, setThreshold] = useState(0.5);
  const [fnFpRatio, setFnFpRatio] = useState(50);

  const metrics = useMemo(() => {
    if (!rows.length) return { tp: 0, fp: 0, fn: 0, cost: 0, precision: 0, recall: 0, curve: [] };
    let tp = 0, fp = 0, fn = 0;
    for (const r of rows) {
      const pred = r.p_c >= threshold ? 1 : 0;
      if (pred === 1 && r.y_true === 1) tp++;
      else if (pred === 1 && r.y_true === 0) fp++;
      else if (pred === 0 && r.y_true === 1) fn++;
    }
    const cost = (fnFpRatio * fn + fp) / rows.length;
    const precision = tp + fp > 0 ? tp / (tp + fp) : 0;
    const recall = tp + fn > 0 ? tp / (tp + fn) : 0;

    const curve = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9].map((th) => {
      let c_fp = 0, c_fn = 0;
      for (const r of rows) {
        const p = r.p_c >= th ? 1 : 0;
        if (p === 1 && r.y_true === 0) c_fp++;
        if (p === 0 && r.y_true === 1) c_fn++;
      }
      return { threshold: th.toFixed(1), expected_cost: Number(((fnFpRatio * c_fn + c_fp) / rows.length).toFixed(2)) };
    });

    return { tp, fp, fn, cost, precision, recall, curve };
  }, [rows, threshold, fnFpRatio]);

  return (
    <div className="studio-card p-6 space-y-4 animate-enter">
      <div>
        <span className="text-[11px] font-mono uppercase tracking-wider text-emerald-400 font-bold">
          Interactive Decision-Threshold &amp; Cost Simulator (Held-Out Band)
        </span>
        <h3 className="text-base font-bold text-white mt-0.5">
          Explore Fraud-Loss vs Analyst-Alert Trade-offs on Real Test Data
        </h3>
        <p className="text-xs text-slate-400 mt-0.5">
          Adjust alert threshold τ_alert and False-Negative / False-Positive cost ratio (C_FN / C_FP) to see live impact on expected cost, precision, and recall.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 items-center">
        <div className="space-y-4 bg-slate-950/70 p-4 rounded-xl border border-slate-800">
          <div>
            <div className="flex justify-between text-xs font-mono mb-1">
              <span className="text-slate-400">Alert Threshold τ</span>
              <span className="text-indigo-300 font-bold">{(threshold * 100).toFixed(0)}%</span>
            </div>
            <input
              type="range"
              min="0.05"
              max="0.95"
              step="0.05"
              value={threshold}
              onChange={(e) => setThreshold(Number(e.target.value))}
              className="w-full accent-indigo-500 cursor-pointer"
            />
          </div>

          <div>
            <div className="flex justify-between text-xs font-mono mb-1">
              <span className="text-slate-400">Cost Ratio C_FN / C_FP</span>
              <span className="text-amber-400 font-bold">{fnFpRatio}×</span>
            </div>
            <input
              type="range"
              min="10"
              max="100"
              step="10"
              value={fnFpRatio}
              onChange={(e) => setFnFpRatio(Number(e.target.value))}
              className="w-full accent-amber-500 cursor-pointer"
            />
          </div>

          <div className="grid grid-cols-2 gap-2 pt-1 font-mono text-xs">
            <div className="bg-slate-900 p-2.5 rounded-lg border border-slate-800">
              <div className="text-[10px] text-slate-400">PRECISION</div>
              <div className="text-sm font-bold text-indigo-300">{(metrics.precision * 100).toFixed(1)}%</div>
            </div>
            <div className="bg-slate-900 p-2.5 rounded-lg border border-slate-800">
              <div className="text-[10px] text-slate-400">RECALL</div>
              <div className="text-sm font-bold text-emerald-400">{(metrics.recall * 100).toFixed(1)}%</div>
            </div>
          </div>
        </div>

        <div className="lg:col-span-2 h-52 bg-slate-950/75 rounded-xl p-3 border border-slate-800">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={metrics.curve}>
              <defs>
                <linearGradient id="costDark" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#10b981" stopOpacity={0.38} />
                  <stop offset="95%" stopColor="#10b981" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
              <XAxis dataKey="threshold" stroke="#64748b" fontSize={11} />
              <YAxis stroke="#64748b" fontSize={11} />
              <Tooltip contentStyle={{ backgroundColor: "#0f172a", border: "1px solid #334155", borderRadius: "8px", color: "#f1f5f9" }} />
              <Area type="monotone" dataKey="expected_cost" name="Expected Cost / Tx" stroke="#10b981" fill="url(#costDark)" strokeWidth={2.5} />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
}
