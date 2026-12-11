import React, { useEffect, useRef, useState } from "react";
import { ExternalLink, Minus, Pause, Play, Plus, RotateCw, SkipForward, Terminal } from "lucide-react";
import HardwareBenchReplica from "./HardwareBenchReplica.jsx";
import SystemWiringMap from "./SystemWiringMap.jsx";

const API_BASE = "http://127.0.0.1:8000";
const WS_URL = "ws://127.0.0.1:8000/ws/console";

export default function VirtualConsole({ auditState, onExternalAuditState }) {
  const wsRef = useRef(null);
  const [wsConnected, setWsConnected] = useState(false);
  const [frame, setFrame] = useState(null);
  const [arm, setArm] = useState("F");
  const [kBudget, setKBudget] = useState(25);
  const [budgetStats, setBudgetStats] = useState({ recall_at_k: 0, expected_cost_r50: 0, n_alerts: 0 });
  const [playing, setPlaying] = useState(false);
  const [log, setLog] = useState([]);

  useEffect(() => {
    const ws = new WebSocket(WS_URL);
    wsRef.current = ws;
    ws.onopen = () => setWsConnected(true);
    ws.onclose = () => setWsConnected(false);
    ws.onmessage = (ev) => {
      const msg = JSON.parse(ev.data);
      setLog((prev) => [ev.data, ...prev.slice(0, 11)]);
      if (msg.t === "verdict" && msg.verdict && onExternalAuditState) {
        onExternalAuditState(msg.verdict);
        setArm(msg.arm || "F");
      } else if (msg.t === "sync") {
        if (msg.verdict?.verdict && onExternalAuditState) {
          onExternalAuditState(msg.verdict.verdict);
        }
        if (msg.arm) setArm(msg.arm);
        if (msg.k) setKBudget(msg.k);
        if (msg.budget) setBudgetStats(msg.budget);
        if (msg.response?.t === "frame") setFrame(msg.response);
        if (typeof msg.playing === "boolean") setPlaying(msg.playing);
      }
    };
    return () => ws.close();
  }, []);

  const sendControl = async (control, value = null) => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ t: "input", control, value }));
    } else {
      await fetch(`${API_BASE}/v1/console/input`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ control, value }),
      });
    }
  };

  useEffect(() => {
    if (!playing) return;
    const id = setInterval(() => sendControl("STEP", 1), 1000);
    return () => clearInterval(id);
  }, [playing]);

  return (
    <div className="space-y-6 animate-enter">
      <div className="studio-card p-6 bg-gradient-to-r from-slate-900 via-indigo-950/50 to-slate-900">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <span className="text-[11px] font-mono uppercase tracking-wider text-emerald-400 font-bold">
              TIER 0 VIRTUAL CONSOLE · LIVE WEBSOCKET SYNC WITH HARDWARE APP (:5174)
            </span>
            <h3 className="text-lg font-bold text-white mt-0.5">
              Synchronized Hardware Console Twin &amp; Alert-Budget Knob
            </h3>
            <p className="text-xs text-slate-300 mt-1 max-w-3xl">
              Both this software app (<code className="text-indigo-300">:5173</code>) and the standalone Hardware Simulator App (<code className="text-emerald-300">:5174</code>) share one WebSocket hub (<code className="text-indigo-300">/ws/console</code>). Actions on either side update both screens instantaneously.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <span className={`px-3 py-1 rounded-full text-xs font-mono font-bold border ${wsConnected ? "bg-emerald-500/20 text-emerald-300 border-emerald-500/30" : "bg-rose-500/20 text-rose-300 border-rose-500/30"}`}>
              {wsConnected ? "● WS SYNCED" : "● WS OFFLINE"}
            </span>
            <a
              href="http://127.0.0.1:5174"
              target="_blank"
              rel="noreferrer"
              className="px-3 py-1.5 rounded-xl text-xs font-mono font-bold bg-indigo-600 hover:bg-indigo-500 text-white flex items-center gap-1.5"
            >
              OPEN HARDWARE APP (:5174) <ExternalLink className="w-3.5 h-3.5" />
            </a>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="studio-card p-6 bg-[#070B14] border-slate-700 space-y-6">
          <div className="flex items-center justify-between">
            <span className="text-xs font-mono text-slate-400">VIRTUAL OLED 128×64</span>
            <div className="flex items-center gap-4 text-[10px] font-mono">
              {["PASS", "PARTIAL", "FAIL"].map((st) => (
                <div key={st} className="flex items-center gap-1.5">
                  <span
                    className={`w-3 h-3 rounded-full ${
                      auditState === st
                        ? st === "PASS"
                          ? "bg-emerald-400 shadow-[0_0_12px_#34d399]"
                          : st === "PARTIAL"
                          ? "bg-amber-400 shadow-[0_0_12px_#fbbf24]"
                          : "bg-rose-500 shadow-[0_0_12px_#f43f5e]"
                        : "bg-slate-800"
                    }`}
                  />
                  <span className={auditState === st ? "text-white font-bold" : "text-slate-500"}>{st}</span>
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-xl bg-[#030712] border-4 border-slate-800 p-5 font-mono text-cyan-300 shadow-inner space-y-2">
            <div className="flex justify-between text-xs border-b border-cyan-500/20 pb-1.5">
              <span className="font-bold text-white bg-cyan-600/40 px-2 py-0.5 rounded">REPLAY [{frame?.ds || "ieee"}]</span>
              <span>SEQ #{frame?.seq || 0} · ARM {arm}</span>
            </div>
            <div className="grid grid-cols-2 gap-2 text-sm pt-1">
              <div>ROW: <span className="text-white font-bold">{frame?.row ?? "—"}</span></div>
              <div>p_c: <span className="text-white font-bold">{frame ? frame.pc.toFixed(4) : "—"}</span></div>
              <div>BAND: <span className={frame?.band ? "text-amber-300 font-bold" : "text-slate-400"}>{frame?.band ? "YES" : "NO"}</span></div>
              <div>DEC: <span className={frame?.dec === "ALERT" ? "text-rose-400 font-bold" : "text-emerald-400 font-bold"}>{frame?.dec || "PASS"}</span></div>
            </div>
            <div className="text-xs text-cyan-400 pt-1 border-t border-cyan-500/20 flex justify-between">
              <span>BUDGET: {kBudget} / 10,000</span>
              <span>q(x): {frame?.q !== null && frame?.q !== undefined ? frame.q : "null"}</span>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 items-center">
            <div className="flex gap-2">
              <button
                onClick={() => sendControl("PLAY_PAUSE", 1)}
                className={`flex-1 py-2.5 rounded-xl font-mono text-xs font-bold flex items-center justify-center gap-1.5 cursor-pointer border ${
                  playing ? "bg-amber-400 text-slate-950 border-amber-300" : "bg-slate-900 text-slate-200 border-slate-700 hover:bg-slate-800"
                }`}
              >
                {playing ? <Pause className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5" />}
                PLAY
              </button>
              <button
                onClick={() => sendControl("STEP", 1)}
                className="flex-1 py-2.5 rounded-xl font-mono text-xs font-bold bg-indigo-600 hover:bg-indigo-500 text-white flex items-center justify-center gap-1.5 cursor-pointer"
              >
                <SkipForward className="w-3.5 h-3.5" /> STEP
              </button>
              <button
                onClick={() => sendControl("ARM_NEXT", 1)}
                className="flex-1 py-2.5 rounded-xl font-mono text-xs font-bold bg-slate-900 hover:bg-slate-800 text-slate-200 border border-slate-700 flex items-center justify-center gap-1.5 cursor-pointer"
              >
                <RotateCw className="w-3.5 h-3.5" /> ARM
              </button>
            </div>

            <div className="flex items-center justify-between bg-slate-900/90 border border-slate-700 rounded-xl p-2.5">
              <span className="text-[11px] font-mono text-slate-400">KNOB K/10k</span>
              <div className="flex items-center gap-2">
                <button onClick={() => sendControl("BUDGET_DELTA", -5)} className="p-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-white cursor-pointer">
                  <Minus className="w-3.5 h-3.5" />
                </button>
                <span className="font-mono font-bold text-indigo-300 w-10 text-center">{kBudget}</span>
                <button onClick={() => sendControl("BUDGET_DELTA", 5)} className="p-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-white cursor-pointer">
                  <Plus className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
          </div>

          <div className="grid grid-cols-3 gap-3 text-xs font-mono">
            <div className="p-3 rounded-xl bg-slate-900 border border-slate-800">
              <div className="text-[10px] text-slate-400">RECALL @ K</div>
              <div className="text-sm font-bold text-emerald-400 mt-0.5">{((budgetStats.recall_at_k || 0) * 100).toFixed(1)}%</div>
            </div>
            <div className="p-3 rounded-xl bg-slate-900 border border-slate-800">
              <div className="text-[10px] text-slate-400">COST (r=50)</div>
              <div className="text-sm font-bold text-amber-300 mt-0.5">{(budgetStats.expected_cost_r50 || 0).toFixed(2)}</div>
            </div>
            <div className="p-3 rounded-xl bg-slate-900 border border-slate-800">
              <div className="text-[10px] text-slate-400">ALERTS</div>
              <div className="text-sm font-bold text-white mt-0.5">{budgetStats.n_alerts || 0}</div>
            </div>
          </div>
        </div>

        <div className="studio-card p-6 space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 text-xs font-mono text-indigo-400 font-bold">
              <Terminal className="w-4 h-4" /> LIVE WEBSOCKET BROADCAST LOG
            </div>
            <span className="text-[11px] font-mono text-slate-400">ws://127.0.0.1:8000/ws/console</span>
          </div>
          <div className="bg-slate-950 rounded-xl border border-slate-800 p-4 h-[340px] overflow-y-auto space-y-2 font-mono text-[11px]">
            {log.map((line, i) => (
              <div key={i} className="text-emerald-300 break-all border-b border-slate-900 pb-1.5">
                &gt; {line}
              </div>
            ))}
          </div>
        </div>
      </div>

      <HardwareBenchReplica
        connected={wsConnected}
        cablePulled={false}
        verdict={auditState}
        arm={arm}
        kBudget={kBudget}
        frame={frame}
        onStepTx={() => sendControl("STEP", 1)}
      />

      <SystemWiringMap
        connected={wsConnected}
        cablePulled={false}
        verdict={auditState}
        arm={arm}
        kBudget={kBudget}
        frame={frame}
      />
    </div>
  );
}
