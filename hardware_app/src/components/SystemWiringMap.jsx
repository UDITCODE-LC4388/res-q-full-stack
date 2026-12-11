import React from "react";

export default function SystemWiringMap({
  connected = true,
  cablePulled = false,
  verdict = "FAIL",
  arm = "F",
  kBudget = 25,
  frame = null,
  ibmHardware = null,
}) {
  const linkOk = connected && !cablePulled;
  const activeColor = !linkOk
    ? "#f43f5e"
    : verdict === "PASS"
    ? "#10b981"
    : verdict === "PARTIAL"
    ? "#f59e0b"
    : "#f43f5e";

  const mappings = [
    { from: "PN532 NFC Reader", to: "ESP32-S3 MCU", bus: "SPI / I2C (SS=GPIO5)", proto: "ISO14443A", output: linkOk ? `row=${frame?.row ?? "—"} dwell=412ms retries=0` : "IDLE" },
    { from: "ATECC608 Secure Element", to: "ESP32-S3 MCU", bus: "I2C (0x60 · SDA21/SCL22)", proto: "ECDSA P-256", output: linkOk ? `sig=OK · ctr=${1200 + (frame?.seq || 0)}` : "LOCKED" },
    { from: "MPU6050 IMU + DS3231 RTC", to: "ESP32-S3 MCU", bus: "I2C (0x68 / 0x57)", proto: "1kHz / chrony", output: linkOk ? `imu=18mg · seq=#${frame?.seq || 0}` : "NO SYNC" },
    { from: "NEO-6M GPS Module", to: "ESP32-S3 MCU", bus: "UART1 (TX=GPIO17, RX=16)", proto: "NMEA 9600", output: "lat=12.97 lon=77.59 (geo-vel)" },
    { from: "SSD1306 OLED + 3 LEDs", to: "ESP32-S3 MCU", bus: "I2C 0x3C · GPIO25/26/27", proto: "Display + 3.3V", output: linkOk ? `LIT=${verdict} · DEC=${frame?.dec || "PASS"}` : "LINK LOST / OFF" },
    { from: "Rotary Encoder + 3 Buttons", to: "ESP32-S3 MCU", bus: "GPIO18/19 · GPIO32/33/14", proto: "IRQ / PULLUP", output: `K=${kBudget}/10k · ARM=${arm}` },
    { from: "ESP32-S3 Terminal (:5174)", to: "Pi 5 / Jetson Orin Nano", bus: "MQTT 5 over mTLS / USB 115200", proto: "Signed JSON v1", output: linkOk ? `MQTT ACK · p_c=${frame ? frame.pc.toFixed(3) : "—"}` : "OFFLINE BUFFER" },
    { from: "Pi 5 / Jetson Orin Nano", to: "FastAPI Service Host (:8000)", bus: "mTLS + WebSocket /ws/console", proto: "k=8 Latents Only", output: linkOk ? `band=${frame?.band ? "IN_BAND" : "OUTSIDE"} · q=${frame?.q ?? "null"}` : "DISCONNECTED" },
    { from: "FastAPI Service Host (:8000)", to: "Software Cockpit (:5173)", bus: "WS Broadcast + REST /v1/*", proto: "Multi-Client Sync", output: `verdict=${verdict} · Recall@K live` },
    { from: "Offline Quantum Shadow (T4)", to: "IBM Quantum (us-east)", bus: "Qiskit Runtime EstimatorV2", proto: "Recorded Run", output: ibmHardware ? `${ibmHardware.backend_name} · ${ibmHardware.job_id} (r=${ibmHardware.pearson_r_vs_exact_simulator.toFixed(3)})` : "ibm_marrakesh · dcdsrhom0k8s738llqpg" },
  ];

  return (
    <div className="w-full rounded-2xl bg-slate-900/90 border border-slate-700/80 p-5 space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <span className="text-[11px] font-mono uppercase tracking-wider text-indigo-400 font-bold">
            FULL 4-TIER HARDWARE &amp; SOFTWARE CONNECTION TOPOLOGY
          </span>
          <h3 className="text-base font-bold text-white mt-0.5">
            Sensors → ESP32-S3 → Pi 5 / Jetson Nano Gateway → FastAPI Hub → Software UI &amp; IBM QPU
          </h3>
        </div>
        <span
          className={`px-3 py-1 rounded-full text-xs font-mono font-bold border ${
            linkOk ? "bg-emerald-500/15 text-emerald-300 border-emerald-500/30" : "bg-rose-500/15 text-rose-300 border-rose-500/30"
          }`}
        >
          {linkOk ? "● ALL 4 TIERS CONNECTED" : "● TERMINAL LINK SEVERED"}
        </span>
      </div>

      {/* 4-Tier SVG Architecture Diagram */}
      <div className="overflow-x-auto bg-[#050811] rounded-xl border border-slate-800 p-3">
        <svg viewBox="0 0 1060 330" className="w-full min-w-[860px]">
          {/* Wires: Sensors -> ESP32-S3 */}
          <path d="M 210 38 L 285 135" stroke="#22d3ee" strokeWidth="1.6" strokeDasharray="4 4" fill="none" />
          <path d="M 210 92 L 285 148" stroke="#10b981" strokeWidth="1.6" fill="none" />
          <path d="M 210 146 L 285 160" stroke="#818cf8" strokeWidth="1.6" strokeDasharray="4 4" fill="none" />
          <path d="M 210 200 L 285 172" stroke="#818cf8" strokeWidth="1.6" strokeDasharray="4 4" fill="none" />
          <path d="M 210 254 L 285 184" stroke={activeColor} strokeWidth="2" fill="none" />
          <path d="M 210 304 L 285 196" stroke="#818cf8" strokeWidth="1.6" strokeDasharray="4 4" fill="none" />

          {/* ESP32-S3 -> Pi 5 / Jetson */}
          <path d="M 445 165 L 515 165" stroke={linkOk ? "#10b981" : "#f43f5e"} strokeWidth="2.8" strokeDasharray="6 4" fill="none" />
          {linkOk && (
            <circle r="4" fill="#10b981">
              <animateMotion dur="1.3s" repeatCount="indefinite" path="M 445 165 L 515 165" />
            </circle>
          )}

          {/* Pi 5 / Jetson -> FastAPI Service Host */}
          <path d="M 695 165 L 760 165" stroke={linkOk ? "#6366f1" : "#f43f5e"} strokeWidth="2.8" strokeDasharray="6 4" fill="none" />
          {linkOk && (
            <circle r="4" fill="#818cf8">
              <animateMotion dur="1.3s" begin="0.4s" repeatCount="indefinite" path="M 695 165 L 760 165" />
            </circle>
          )}

          {/* FastAPI -> Software UI / Hardware UI / IBM QPU */}
          <path d="M 900 140 L 945 55" stroke="#6366f1" strokeWidth="2" strokeDasharray="4 4" fill="none" />
          <path d="M 900 165 L 945 165" stroke="#10b981" strokeWidth="2" fill="none" />
          <path d="M 900 190 L 945 275" stroke="#f59e0b" strokeWidth="2" strokeDasharray="4 4" fill="none" />

          {/* Column 1: Sensors & Peripherals */}
          {[
            { y: 16, title: "PN532 NFC Reader", sub: "SPI/I2C · NTAG213", c: "#22d3ee" },
            { y: 70, title: "ATECC608 Secure", sub: "I2C 0x60 · ECDSA P-256", c: "#10b981" },
            { y: 124, title: "MPU6050 IMU + RTC", sub: "I2C 0x68/57 · Shock", c: "#818cf8" },
            { y: 178, title: "NEO-6M GPS", sub: "UART · Geo-Velocity", c: "#818cf8" },
            { y: 232, title: "SSD1306 + 3 LEDs", sub: "I2C 0x3C · GPIO25-27", c: activeColor },
            { y: 282, title: "Encoder + 3 Buttons", sub: "GPIO18/19 · 32/33/14", c: "#818cf8" },
          ].map((n) => (
            <g key={n.title}>
              <rect x="10" y={n.y} width="200" height="42" rx="8" fill="#0f172a" stroke={n.c} strokeWidth="1.3" />
              <text x="20" y={n.y + 17} className="fill-white text-[10.5px] font-mono font-bold">{n.title}</text>
              <text x="20" y={n.y + 31} className="fill-slate-400 text-[9px] font-mono">{n.sub}</text>
            </g>
          ))}

          {/* Column 2: ESP32-S3 Terminal MCU */}
          <rect x="285" y="110" width="160" height="110" rx="12" fill="#111827" stroke={linkOk ? "#10b981" : "#f43f5e"} strokeWidth="2" />
          <text x="365" y="138" textAnchor="middle" className="fill-white text-[12px] font-mono font-bold">ESP32-S3 MCU</text>
          <text x="365" y="155" textAnchor="middle" className="fill-slate-400 text-[9px] font-mono">Sign + Seq + Buffer</text>
          <text x="365" y="172" textAnchor="middle" className="fill-emerald-400 text-[9px] font-mono">MQTT 5 mTLS / USB</text>
          <text x="365" y="192" textAnchor="middle" className="fill-cyan-300 text-[9px] font-mono">GPIO Timing Pulse</text>

          {/* Column 3: Raspberry Pi 5 / Jetson Orin Nano Edge Gateway */}
          <rect x="515" y="95" width="180" height="140" rx="12" fill="#111827" stroke="#6366f1" strokeWidth="2" />
          <text x="605" y="122" textAnchor="middle" className="fill-white text-[11.5px] font-mono font-bold">PI 5 / JETSON NANO</text>
          <text x="605" y="139" textAnchor="middle" className="fill-indigo-300 text-[9px] font-mono">Mosquitto + SQLite</text>
          <text x="605" y="156" textAnchor="middle" className="fill-slate-300 text-[9px] font-mono">ONNX GBDT + AE front</text>
          <text x="605" y="173" textAnchor="middle" className="fill-slate-300 text-[9px] font-mono">Isotonic + Band Router</text>
          <text x="605" y="190" textAnchor="middle" className="fill-emerald-400 text-[9px] font-mono">SupCon (d → k=8)</text>
          <text x="605" y="212" textAnchor="middle" className="fill-amber-300 text-[8.5px] font-mono">RAW DATA STAYS HERE</text>

          {/* Column 4: FastAPI Service Host */}
          <rect x="760" y="110" width="140" height="110" rx="12" fill="#111827" stroke="#6366f1" strokeWidth="2" />
          <text x="830" y="138" textAnchor="middle" className="fill-white text-[11.5px] font-mono font-bold">FASTAPI HOST</text>
          <text x="830" y="155" textAnchor="middle" className="fill-slate-400 text-[9px] font-mono">127.0.0.1:8000</text>
          <text x="830" y="172" textAnchor="middle" className="fill-indigo-300 text-[9px] font-mono">Async Queue + WS</text>
          <text x="830" y="192" textAnchor="middle" className="fill-emerald-300 text-[9px] font-mono">Audit Gate ({verdict})</text>

          {/* Column 5: UIs & IBM QPU */}
          <rect x="945" y="24" width="105" height="60" rx="8" fill="#0f172a" stroke="#6366f1" strokeWidth="1.4" />
          <text x="997" y="49" textAnchor="middle" className="fill-white text-[10px] font-mono font-bold">SOFTWARE UI</text>
          <text x="997" y="66" textAnchor="middle" className="fill-indigo-300 text-[9px] font-mono">:5173 (Synced)</text>

          <rect x="945" y="135" width="105" height="60" rx="8" fill="#0f172a" stroke="#10b981" strokeWidth="1.4" />
          <text x="997" y="160" textAnchor="middle" className="fill-white text-[10px] font-mono font-bold">HARDWARE UI</text>
          <text x="997" y="177" textAnchor="middle" className="fill-emerald-300 text-[9px] font-mono">:5174 (Twin)</text>

          <rect x="945" y="245" width="105" height="60" rx="8" fill="#0f172a" stroke="#f59e0b" strokeWidth="1.4" />
          <text x="997" y="270" textAnchor="middle" className="fill-white text-[10px] font-mono font-bold">IBM QPU (T4)</text>
          <text x="997" y="287" textAnchor="middle" className="fill-amber-300 text-[9px] font-mono">ibm_marrakesh</text>
        </svg>
      </div>

      {/* Live Pin/Bus Mapping & Output Table */}
      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs font-mono">
          <thead className="text-slate-400 border-b border-slate-800">
            <tr>
              <th className="py-2 px-3">SOURCE COMPONENT</th>
              <th className="py-2 px-3">TARGET</th>
              <th className="py-2 px-3">PIN / BUS / ENDPOINT</th>
              <th className="py-2 px-3">PROTOCOL</th>
              <th className="py-2 px-3">LIVE OUTPUT</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/70">
            {mappings.map((m) => (
              <tr key={m.from} className="hover:bg-slate-800/40">
                <td className="py-2 px-3 text-white font-semibold">{m.from}</td>
                <td className="py-2 px-3 text-slate-300">{m.to}</td>
                <td className="py-2 px-3 text-indigo-300">{m.bus}</td>
                <td className="py-2 px-3 text-slate-400">{m.proto}</td>
                <td className="py-2 px-3 text-emerald-300 font-semibold">{m.output}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
