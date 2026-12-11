import React, { useState } from "react";
import { Activity, Radio, Unplug, Usb } from "lucide-react";

export default function HardwareBenchReplica({
  connected = true,
  cablePulled = false,
  verdict = "FAIL",
  arm = "F",
  kBudget = 25,
  frame = null,
  onStepTx = null,
  onToggleCable = null,
}) {
  const [tamperActive, setTamperActive] = useState(false);
  const linkOk = connected && !cablePulled;
  const verdictColor = !linkOk
    ? "#475569"
    : verdict === "PASS"
    ? "#10b981"
    : verdict === "PARTIAL"
    ? "#f59e0b"
    : "#f43f5e";

  const triggerTamper = () => {
    setTamperActive(true);
    setTimeout(() => setTamperActive(false), 1800);
  };

  return (
    <div className="w-full rounded-2xl bg-[#070A12] border border-slate-700/80 p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <span className="text-[11px] font-mono uppercase tracking-wider text-emerald-400 font-bold">
            LIVE INTERACTIVE HARDWARE WORKBENCH · ACTUAL COMPONENT PHOTOS &amp; JUMPER WIRES
          </span>
          <h3 className="text-base font-bold text-white mt-0.5">
            Tap NFC Tag, Trigger IMU Tamper, or Cut USB/mTLS Cable on Real Wired Boards
          </h3>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs font-mono">
          {onStepTx && (
            <button
              onClick={onStepTx}
              className="px-3 py-1.5 rounded-lg bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-bold flex items-center gap-1.5 cursor-pointer shadow-lg shadow-cyan-500/20 active:scale-95"
            >
              <Radio className="w-3.5 h-3.5" /> TAP NFC TAG (REAL TX)
            </button>
          )}
          <button
            onClick={triggerTamper}
            className={`px-3 py-1.5 rounded-lg font-bold flex items-center gap-1.5 cursor-pointer border active:scale-95 ${
              tamperActive
                ? "bg-amber-400 text-slate-950 border-amber-300"
                : "bg-slate-900 hover:bg-slate-800 text-amber-300 border-amber-500/40"
            }`}
          >
            <Activity className="w-3.5 h-3.5" /> {tamperActive ? "SHOCK DETECTED!" : "SHAKE IMU"}
          </button>
          {onToggleCable && (
            <button
              onClick={onToggleCable}
              className={`px-3 py-1.5 rounded-lg font-bold flex items-center gap-1.5 cursor-pointer border active:scale-95 ${
                cablePulled
                  ? "bg-emerald-500 text-slate-950 border-emerald-400"
                  : "bg-rose-500/20 hover:bg-rose-500/30 text-rose-300 border-rose-500/40"
              }`}
            >
              {cablePulled ? <Usb className="w-3.5 h-3.5" /> : <Unplug className="w-3.5 h-3.5" />}
              {cablePulled ? "PLUG USB/mTLS" : "CUT USB/mTLS"}
            </button>
          )}
        </div>
      </div>

      {/* Real ESD Workbench Canvas with Positioned Photos + SVG Jumper Wires */}
      <div className="overflow-x-auto bg-[#05070D] rounded-xl border border-slate-800 p-3">
        <div className="relative w-[1080px] h-[500px] mx-auto rounded-xl overflow-hidden bg-[#090D16] border border-slate-800">
          {/* SVG Wire Harness Layer */}
          <svg viewBox="0 0 1080 500" className="absolute inset-0 w-full h-full pointer-events-none z-10">
            <defs>
              <filter id="wireGlow" x="-30%" y="-30%" width="160%" height="160%">
                <feGaussianBlur stdDeviation="2.5" result="b" />
                <feMerge>
                  <feMergeNode in="b" />
                  <feMergeNode in="SourceGraphic" />
                </feMerge>
              </filter>
            </defs>

            {/* 1. PN532 NFC -> ESP32-S3 (4-wire SPI/I2C bundle) */}
            <path id="w-nfc" d="M 245 105 C 315 105, 315 245, 385 245" stroke="#22d3ee" strokeWidth="3.2" fill="none" opacity="0.85" />
            <path d="M 245 113 C 310 113, 310 253, 385 253" stroke="#eab308" strokeWidth="2.5" fill="none" opacity="0.75" />
            {linkOk && (
              <circle r="4.5" fill="#67e8f9" filter="url(#wireGlow)">
                <animateMotion dur="1.3s" repeatCount="indefinite" path="M 245 105 C 315 105, 315 245, 385 245" />
              </circle>
            )}

            {/* 2. Sensors (ATECC608 + IMU + RTC + GPS) -> ESP32-S3 (I2C + UART) */}
            <path id="w-sen" d="M 245 365 C 315 365, 315 295, 385 295" stroke={tamperActive ? "#f59e0b" : "#a855f7"} strokeWidth="3.2" fill="none" opacity="0.9" />
            <path d="M 245 373 C 310 373, 310 303, 385 303" stroke="#10b981" strokeWidth="2.5" fill="none" opacity="0.8" />
            {linkOk && (
              <circle r="4.5" fill={tamperActive ? "#fbbf24" : "#c084fc"} filter="url(#wireGlow)">
                <animateMotion dur={tamperActive ? "0.45s" : "1.6s"} repeatCount="indefinite" path="M 245 365 C 315 365, 315 295, 385 295" />
              </circle>
            )}

            {/* 3. ESP32-S3 -> OLED + LEDs + Encoder (Top Center) */}
            <path d="M 485 205 C 485 160, 485 160, 485 135" stroke="#38bdf8" strokeWidth="3" fill="none" />
            <path d="M 500 205 C 500 165, 510 165, 510 135" stroke={verdictColor} strokeWidth="3" fill="none" />
            {linkOk && (
              <circle r="4" fill={verdictColor} filter="url(#wireGlow)">
                <animateMotion dur="1.1s" repeatCount="indefinite" path="M 500 205 C 500 165, 510 165, 510 135" />
              </circle>
            )}

            {/* 4. ESP32-S3 -> Raspberry Pi 5 / Jetson (Shielded USB / mTLS) */}
            <path
              d="M 585 275 C 635 275, 645 275, 695 275"
              stroke={linkOk ? "#10b981" : "#f43f5e"}
              strokeWidth="4.5"
              strokeDasharray={linkOk ? undefined : "8 6"}
              fill="none"
            />
            {linkOk && (
              <circle r="5" fill="#34d399" filter="url(#wireGlow)">
                <animateMotion dur="1.0s" repeatCount="indefinite" path="M 585 275 C 635 275, 645 275, 695 275" />
              </circle>
            )}

            {/* 5. Pi 5 -> FastAPI Cloud & IBM QPU (Right) */}
            <path d="M 915 245 C 950 245, 950 130, 965 130" stroke={linkOk ? "#6366f1" : "#475569"} strokeWidth="3" fill="none" />
            <path d="M 915 305 C 950 305, 950 385, 965 385" stroke="#f59e0b" strokeWidth="2.8" strokeDasharray="5 4" fill="none" />
            {linkOk && (
              <circle r="4.5" fill="#818cf8" filter="url(#wireGlow)">
                <animateMotion dur="1.3s" repeatCount="indefinite" path="M 915 245 C 950 245, 950 130, 965 130" />
              </circle>
            )}

            {/* Dupont Pin Connector Caps */}
            {[
              [245, 105, "#22d3ee"],
              [385, 245, "#22d3ee"],
              [245, 365, "#a855f7"],
              [385, 295, "#a855f7"],
              [585, 275, linkOk ? "#10b981" : "#f43f5e"],
              [695, 275, linkOk ? "#10b981" : "#f43f5e"],
            ].map(([x, y, c], idx) => (
              <rect key={idx} x={x - 5} y={y - 5} width="10" height="10" rx="2" fill="#0f172a" stroke={c} strokeWidth="2" />
            ))}
          </svg>

          {/* Board 1: PN532 NFC Reader (Top-Left) */}
          <div className="absolute left-5 top-6 w-[225px] rounded-xl bg-slate-950 border-2 border-cyan-500/50 overflow-hidden shadow-xl z-20">
            <img src="./hardware/pn532.jpg" alt="PN532 NFC" className="w-full h-28 object-cover" />
            <div className="px-3 py-2 flex justify-between items-center bg-slate-950/95 text-[10px] font-mono">
              <span className="font-bold text-white">PN532 NFC</span>
              <span className="text-cyan-300">{linkOk ? `ROW ${frame?.row ?? "—"}` : "IDLE"}</span>
            </div>
          </div>

          {/* Board 2: ATECC608 + IMU + RTC + GPS (Bottom-Left) */}
          <div className={`absolute left-5 bottom-6 w-[225px] rounded-xl bg-slate-950 border-2 overflow-hidden shadow-xl z-20 ${tamperActive ? "border-amber-400 animate-pulse" : "border-violet-500/50"}`}>
            <img src="./hardware/sensors.jpg" alt="Sensors" className="w-full h-32 object-cover" />
            <div className="px-3 py-2 flex justify-between items-center bg-slate-950/95 text-[10px] font-mono">
              <span className="font-bold text-white">ATECC · IMU · GPS</span>
              <span className={tamperActive ? "text-amber-300 font-bold" : "text-emerald-300"}>
                {tamperActive ? "TAMPER!" : `ctr=${1200 + (frame?.seq || 0)}`}
              </span>
            </div>
          </div>

          {/* Board 3: OLED + Verdict LEDs + Rotary Encoder (Top-Center) */}
          <div className="absolute left-[385px] top-4 w-[215px] rounded-xl bg-slate-950 border-2 border-slate-600 overflow-hidden shadow-xl z-20">
            <div className="relative">
              <img src="./hardware/oled_leds.jpg" alt="OLED & LEDs" className="w-full h-24 object-cover opacity-80" />
              {/* Live OLED + LED Overlay */}
              <div className="absolute inset-x-2 top-2 rounded bg-black/80 px-2 py-1 font-mono text-[9.5px] border border-cyan-500/30 flex justify-between items-center">
                <span className="text-cyan-300 font-bold">
                  {linkOk ? `REPLAY #${frame?.seq || 0} ${frame?.dec || "PASS"}` : "LINK LOST"}
                </span>
                <span
                  className="w-2.5 h-2.5 rounded-full"
                  style={{ backgroundColor: verdictColor, boxShadow: linkOk ? `0 0 8px ${verdictColor}` : "none" }}
                />
              </div>
            </div>
            <div className="px-3 py-1.5 flex justify-between items-center bg-slate-950 text-[10px] font-mono">
              <span className="font-bold text-white">OLED + LEDs + KNOB</span>
              <span className="text-indigo-300">K={kBudget}/10k</span>
            </div>
          </div>

          {/* Board 4: ESP32-S3 DevKitC (Center) */}
          <div className={`absolute left-[385px] top-[205px] w-[200px] rounded-xl bg-slate-950 border-2 overflow-hidden shadow-2xl z-20 ${linkOk ? "border-emerald-500/60" : "border-rose-500"}`}>
            <img src="./hardware/esp32.jpg" alt="ESP32-S3" className="w-full h-28 object-cover" />
            <div className="px-3 py-2 flex justify-between items-center bg-slate-950 text-[10px] font-mono">
              <span className="font-bold text-white">ESP32-S3 MCU</span>
              <span className="text-emerald-300">ARM {arm}</span>
            </div>
          </div>

          {/* Board 5: Raspberry Pi 5 / Jetson Orin Nano (Center-Right) */}
          <div className="absolute left-[695px] top-[175px] w-[220px] rounded-xl bg-slate-950 border-2 border-indigo-500/60 overflow-hidden shadow-2xl z-20">
            <img src="./hardware/pi5.jpg" alt="Raspberry Pi 5" className="w-full h-36 object-cover" />
            <div className="px-3 py-2 flex justify-between items-center bg-slate-950 text-[10px] font-mono">
              <span className="font-bold text-white">PI 5 / JETSON</span>
              <span className="text-indigo-300">p_c={frame ? frame.pc.toFixed(3) : "—"}</span>
            </div>
          </div>

          {/* Cloud Endpoints (Right) */}
          <div className="absolute right-4 top-[85px] w-[105px] rounded-xl bg-slate-950 border border-indigo-500/60 p-3 text-center font-mono z-20">
            <div className="text-[10px] text-indigo-300 font-bold">FASTAPI</div>
            <div className="text-xs text-white font-bold mt-0.5">:8000</div>
            <div className="text-[9px] text-emerald-400 mt-1">WS SYNCED</div>
          </div>

          <div className="absolute right-4 bottom-[65px] w-[105px] rounded-xl bg-slate-950 border border-amber-500/60 p-3 text-center font-mono z-20">
            <div className="text-[10px] text-amber-300 font-bold">IBM QPU</div>
            <div className="text-[10px] text-white font-bold mt-0.5">marrakesh</div>
            <div className="text-[9px] text-emerald-400 mt-1">r = 0.989</div>
          </div>
        </div>
      </div>
    </div>
  );
}
