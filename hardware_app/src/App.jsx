import React, { useEffect, useRef, useState } from "react";
import { Cpu, Minus, Pause, Play, Plus, RotateCw, SkipForward, Unplug, Usb, Wifi } from "lucide-react";
import HardwareBenchReplica from "./components/HardwareBenchReplica.jsx";
import SystemWiringMap from "./components/SystemWiringMap.jsx";

import { API_BASE, SOFTWARE_APP_URL, WS_URL } from "./config.js";

export default function App() {
  const wsRef = useRef(null);
  const [connected, setConnected] = useState(false);
  const [cablePulled, setCablePulled] = useState(false);
  const [verdict, setVerdict] = useState("FAIL");
  const [arm, setArm] = useState("F");
  const [kBudget, setKBudget] = useState(25);
  const [frame, setFrame] = useState(null);
  const [budgetStats, setBudgetStats] = useState({ recall_at_k: 0, expected_cost_r50: 0, n_alerts: 0 });
  const [playing, setPlaying] = useState(false);
  const [logs, setLogs] = useState([]);

  const connectWS = () => {
    if (cablePulled) return;
    const ws = new WebSocket(WS_URL);
    wsRef.current = ws;

    ws.onopen = () => {
      setConnected(true);
      ws.send(JSON.stringify({ t: "input", control: "STEP", value: 1 }));
    };

    ws.onmessage = (ev) => {
      const msg = JSON.parse(ev.data);
      setLogs((prev) => [ev.data, ...prev.slice(0, 14)]);
      if (msg.t === "verdict") {
        setVerdict(msg.verdict);
        setArm(msg.arm);
      } else if (msg.t === "sync") {
        if (msg.verdict) {
          setVerdict(msg.verdict.verdict);
          setArm(msg.verdict.arm);
        }
        if (msg.k) setKBudget(msg.k);
        if (msg.budget) setBudgetStats(msg.budget);
        if (msg.response?.t === "frame") setFrame(msg.response);
        if (typeof msg.playing === "boolean") setPlaying(msg.playing);
      }
    };

    ws.onclose = () => setConnected(false);
  };

  useEffect(() => {
    if (!cablePulled) {
      connectWS();
    } else {
      wsRef.current?.close();
      setConnected(false);
      setPlaying(false);
    }
    return () => wsRef.current?.close();
  }, [cablePulled]);

  useEffect(() => {
    if (!playing || cablePulled || !connected) return;
    const id = setInterval(() => {
      wsRef.current?.send(JSON.stringify({ t: "input", control: "STEP", value: 1 }));
    }, 1000);
    return () => clearInterval(id);
  }, [playing, cablePulled, connected]);

  const sendInput = async (control, value = 1) => {
    if (cablePulled) return;
    if (connected && wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ t: "input", control, value }));
      return;
    }
    try {
      const res = await fetch(`${API_BASE}/v1/console/input`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ control, value }),
      });
      if (!res.ok) return;
      const msg = await res.json();
      if (msg.verdict) setVerdict(msg.verdict.verdict);
      if (msg.arm) setArm(msg.arm);
      if (msg.k) setKBudget(msg.k);
      if (msg.budget) setBudgetStats(msg.budget);
      if (typeof msg.playing === "boolean") setPlaying(msg.playing);
      if (msg.response?.t === "frame") {
        setFrame(msg.response);
        setLedPulse((p) => p + 1);
        setLogs((prev) => [
          {
            seq: msg.response.seq,
            tx: msg.response.tx,
            pc: msg.response.pc,
            band: msg.response.band,
            q: msg.response.q,
            alert: msg.response.alert,
            truth: msg.response.truth,
          },
          ...prev.slice(0, 14),
        ]);
      }
    } catch {
      // ignore transient network errors
    }
  };

  const knobDeg = ((kBudget - 5) / 95) * 270 - 135;

  return (
    <div className="min-h-screen p-6 flex flex-col items-center justify-center gap-6">
      {/* Top Status Strip */}
      <div className="w-full max-w-7xl flex flex-wrap items-center justify-between gap-3 px-4 py-2.5 rounded-xl bg-slate-900/90 border border-slate-800 text-xs font-mono">
        <div className="flex items-center gap-2.5">
          <Cpu className="w-4 h-4 text-emerald-400" />
          <span className="font-bold text-white">RESQ-FRAUD HARDWARE SIMULATOR</span>
          <span className="text-slate-400">· TIER 1 ESP32 TWIN (:5174)</span>
        </div>
        <div className="flex items-center gap-3">
          <span className={connected && !cablePulled ? "text-emerald-400" : "text-rose-400"}>
            {connected && !cablePulled ? "● SYNCED WITH :5173 & :8000" : "● LINK LOST"}
          </span>
          <button
            onClick={() => setCablePulled((c) => !c)}
            className={`px-3 py-1 rounded-lg font-bold flex items-center gap-1.5 cursor-pointer transition-all ${
              cablePulled ? "bg-emerald-500 text-slate-950" : "bg-rose-500/20 text-rose-300 border border-rose-500/40"
            }`}
          >
            {cablePulled ? <Usb className="w-3.5 h-3.5" /> : <Unplug className="w-3.5 h-3.5" />}
            {cablePulled ? "RECONNECT USB" : "SIMULATE CABLE PULL"}
          </button>
        </div>
      </div>

      {/* Physical Enclosure */}
      <div className="w-full max-w-7xl rounded-3xl bg-gradient-to-b from-[#161B26] to-[#0B0F17] border-2 border-slate-700/80 shadow-2xl p-6 sm:p-8 space-y-6">
        {/* Enclosure Header + 3 Physical LEDs */}
        <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-800 pb-4">
          <div>
            <div className="text-[11px] font-mono text-slate-400">ENCLOSURE LABEL</div>
            <div className="text-sm font-bold text-white font-mono tracking-wide">
              REPLAY · HELD-OUT REAL TRANSACTIONS (NO CARD DATA)
            </div>
          </div>

          <div className="flex items-center gap-5 bg-slate-950 px-4 py-2 rounded-xl border border-slate-800 font-mono text-[11px]">
            <div className="flex items-center gap-2">
              <span
                className={`w-3.5 h-3.5 rounded-full transition-all ${
                  !cablePulled && verdict === "PASS" ? "bg-emerald-400 shadow-[0_0_16px_#34d399]" : "bg-slate-800"
                }`}
              />
              <span className={!cablePulled && verdict === "PASS" ? "text-emerald-300 font-bold" : "text-slate-600"}>PASS</span>
            </div>
            <div className="flex items-center gap-2">
              <span
                className={`w-3.5 h-3.5 rounded-full transition-all ${
                  !cablePulled && verdict === "PARTIAL" ? "bg-amber-400 shadow-[0_0_16px_#fbbf24]" : "bg-slate-800"
                }`}
              />
              <span className={!cablePulled && verdict === "PARTIAL" ? "text-amber-300 font-bold" : "text-slate-600"}>PARTIAL</span>
            </div>
            <div className="flex items-center gap-2">
              <span
                className={`w-3.5 h-3.5 rounded-full transition-all ${
                  !cablePulled && verdict === "FAIL" ? "bg-rose-500 shadow-[0_0_16px_#f43f5e]" : "bg-slate-800"
                }`}
              />
              <span className={!cablePulled && verdict === "FAIL" ? "text-rose-300 font-bold" : "text-slate-600"}>FAIL</span>
            </div>
          </div>
        </div>

        {/* SSD1306 128x64 OLED Display */}
        <div className="rounded-2xl bg-[#02060D] border-4 border-slate-800 p-6 font-mono shadow-inner min-h-[175px] flex flex-col justify-between">
          {cablePulled || !connected ? (
            <div className="h-32 flex flex-col items-center justify-center text-rose-400">
              <div className="text-2xl font-bold tracking-widest animate-pulse">LINK LOST</div>
              <div className="text-xs text-slate-500 mt-1">All verdict LEDs switched off · Awaiting gateway</div>
            </div>
          ) : (
            <>
              <div className="flex justify-between items-center text-xs border-b border-cyan-500/20 pb-2">
                <span className="px-2 py-0.5 rounded bg-cyan-500/25 text-cyan-200 font-bold">
                  REPLAY [{frame?.ds || "ieee"}]
                </span>
                <span className="text-cyan-300">SEQ #{frame?.seq || 0} · ARM {arm}</span>
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 py-3 text-sm">
                <div>
                  <div className="text-[10px] text-cyan-500">ROW INDEX</div>
                  <div className="text-white font-bold">{frame?.row ?? "—"}</div>
                </div>
                <div>
                  <div className="text-[10px] text-cyan-500">CLASSICAL p_c</div>
                  <div className="text-white font-bold">{frame ? frame.pc.toFixed(4) : "—"}</div>
                </div>
                <div>
                  <div className="text-[10px] text-cyan-500">UNCERTAIN BAND</div>
                  <div className={frame?.band ? "text-amber-300 font-bold" : "text-slate-400"}>
                    {frame?.band ? "IN BAND" : "OUTSIDE"}
                  </div>
                </div>
                <div>
                  <div className="text-[10px] text-cyan-500">DECISION</div>
                  <div className={frame?.dec === "ALERT" ? "text-rose-400 font-bold" : "text-emerald-400 font-bold"}>
                    {frame?.dec || "PASS"}
                  </div>
                </div>
              </div>
              <div className="flex justify-between text-xs text-cyan-400 border-t border-cyan-500/20 pt-2">
                <span>ALERT BUDGET: {kBudget} / 10,000</span>
                <span>q(x): {frame?.q !== null && frame?.q !== undefined ? frame.q : "null"}</span>
                <span>RECALL@K: {((budgetStats.recall_at_k || 0) * 100).toFixed(1)}%</span>
              </div>
            </>
          )}
        </div>

        {/* Physical Controls: 3 Push Buttons + Rotary Encoder */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6 items-center">
          <div className="space-y-2">
            <div className="text-[10px] font-mono text-slate-400 uppercase">GPIO Tactile Push Buttons</div>
            <div className="grid grid-cols-3 gap-3">
              <button
                onClick={() => sendInput("PLAY_PAUSE", 1)}
                className={`py-3.5 rounded-2xl font-mono text-xs font-bold flex flex-col items-center gap-1 cursor-pointer border transition-all active:scale-95 ${
                  playing
                    ? "bg-amber-400 text-slate-950 border-amber-300"
                    : "bg-slate-900 hover:bg-slate-800 text-white border-slate-700"
                }`}
              >
                {playing ? <Pause className="w-4 h-4" /> : <Play className="w-4 h-4" />}
                PLAY/PAUSE
              </button>
              <button
                onClick={() => sendInput("STEP", 1)}
                className="py-3.5 rounded-2xl font-mono text-xs font-bold bg-indigo-600 hover:bg-indigo-500 text-white flex flex-col items-center gap-1 cursor-pointer active:scale-95 shadow-lg shadow-indigo-500/20"
              >
                <SkipForward className="w-4 h-4" />
                STEP 1 TX
              </button>
              <button
                onClick={() => sendInput("ARM_NEXT", 1)}
                className="py-3.5 rounded-2xl font-mono text-xs font-bold bg-slate-900 hover:bg-slate-800 text-white border border-slate-700 flex flex-col items-center gap-1 cursor-pointer active:scale-95"
              >
                <RotateCw className="w-4 h-4" />
                ARM ({arm})
              </button>
            </div>
          </div>

          <div className="flex items-center justify-between bg-slate-950/80 border border-slate-800 rounded-2xl p-4">
            <div>
              <div className="text-[10px] font-mono text-slate-400 uppercase">Rotary Encoder Knob</div>
              <div className="text-sm font-bold text-white font-mono mt-0.5">{kBudget} alerts / 10k</div>
              <div className="text-[11px] font-mono text-emerald-400 mt-0.5">
                Cost r=50: {(budgetStats.expected_cost_r50 || 0).toFixed(2)}
              </div>
            </div>
            <div className="flex items-center gap-3">
              <button
                onClick={() => sendInput("BUDGET_DELTA", -5)}
                className="p-2.5 rounded-xl bg-slate-900 hover:bg-slate-800 border border-slate-700 text-white cursor-pointer active:scale-95"
              >
                <Minus className="w-4 h-4" />
              </button>
              <div className="w-14 h-14 rounded-full bg-gradient-to-b from-slate-700 to-slate-900 border-2 border-slate-600 flex items-center justify-center shadow-lg">
                <div
                  className="w-1.5 h-5 bg-indigo-400 rounded-full origin-bottom transition-transform duration-200"
                  style={{ transform: `rotate(${knobDeg}deg) translateY(-6px)` }}
                />
              </div>
              <button
                onClick={() => sendInput("BUDGET_DELTA", 5)}
                className="p-2.5 rounded-xl bg-slate-900 hover:bg-slate-800 border border-slate-700 text-white cursor-pointer active:scale-95"
              >
                <Plus className="w-4 h-4" />
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* Photorealistic Board & Sensor Workbench Replica */}
      <div className="w-full max-w-7xl">
        <HardwareBenchReplica
          connected={connected}
          cablePulled={cablePulled}
          verdict={verdict}
          arm={arm}
          kBudget={kBudget}
          frame={frame}
          onStepTx={() => sendInput("STEP", 1)}
          onToggleCable={() => setCablePulled((c) => !c)}
        />
      </div>

      {/* End-to-End Component Wiring & Pin/Output Map */}
      <div className="w-full max-w-7xl">
        <SystemWiringMap
          connected={connected}
          cablePulled={cablePulled}
          verdict={verdict}
          arm={arm}
          kBudget={kBudget}
          frame={frame}
        />
      </div>

      {/* Live Serial/WebSocket Frame Monitor */}
      <div className="w-full max-w-7xl rounded-2xl bg-slate-950/90 border border-slate-800 p-4 font-mono text-[11px]">
        <div className="text-slate-400 mb-2">LIVE GATEWAY SYNC STREAM (115200 BAUD / WS)</div>
        <div className="max-h-32 overflow-y-auto space-y-1">
          {logs.map((l, i) => (
            <div key={i} className="text-emerald-300 break-all">
              &lt; {l}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
