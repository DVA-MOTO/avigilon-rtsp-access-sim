import React, {useState} from 'react';

interface Subsystem {
  id: string;
  layer: string;
  title: string;
  files: string[];
  protocol: string;
  summary: string;
  resilience: string;
}

const SUBSYSTEMS: Subsystem[] = [
  {
    id: 'webui',
    layer: 'Layer 1 — Control Plane',
    title: 'React + TypeScript Timeline WebUI',
    files: ['web-ui/src/App.tsx', 'web-ui/src/components/TimelineEditor.tsx', 'web-ui/src/components/HelpGuideModal.tsx'],
    protocol: 'HTTP REST + Live Telemetry Poll (Default TCP 8080)',
    summary: 'Frame-accurate HTML5 video scrubbing (-1f/+1f, -100ms/+100ms), streamlined single-target PTS capture, bench-test firing, one-click Pico UF2 flashing, and JSON scenario export/import.',
    resilience: 'Compiled static React SPA served directly by FastAPI; automatically reflects dynamic RTSP/HTTP port shifts.',
  },
  {
    id: 'orchestrator',
    layer: 'Layer 2 — Backend & Storage',
    title: 'FastAPI Orchestrator & SQLite WAL Store',
    files: ['orchestrator/__main__.py', 'orchestrator/api/', 'orchestrator/storage/'],
    protocol: 'Python 3.12 Asyncio + SQLite Write-Ahead Logging (WAL)',
    summary: 'Manages stream workers, PTS schedules, credential bit-packing (26/34/35/37-bit Wiegand & Raw Hex), dynamic port collision checks against Avigilon MediaGatewayService, and audit logging.',
    resilience: 'Atomic SQLite WAL transactions preserve scheduled events across power loss; supervised by WinSW Windows Service.',
  },
  {
    id: 'media',
    layer: 'Layer 3 — RTSP Video Engine',
    title: 'FFmpeg Loop Publisher + MediaMTX Broker',
    files: ['bin/mediamtx.exe', 'runtime/ffmpeg/bin/ffmpeg.exe', 'deploy/windows/mediamtx.yml'],
    protocol: 'RTSP / RTP over TCP & UDP (Default TCP 8554, auto-fallback 8555)',
    summary: 'Normalizes uploaded MP4/MKV clips into constant-FPS closed-GOP H.264 streams and publishes infinitely (-re -stream_loop -1 -c:v copy) into MediaMTX.',
    resilience: 'MediaMTX keeps downstream RTSP TCP sockets open for Avigilon Unity Video and Alta Cloud Connector across loop wraps; stalled workers restart in isolation.',
  },
  {
    id: 'scheduler',
    layer: 'Layer 4 — Precision Timing',
    title: 'Circular PTS Crossing Scheduler & Watchdog',
    files: ['orchestrator/scheduler/', 'orchestrator/supervisor/service_control.py', 'deploy/windows/watchdog-check.ps1'],
    protocol: 'Modular Loop-Wrapped Presentation Timestamp (PTS) Evaluator',
    summary: 'Evaluates media presentation timestamps (with +/- millisecond VMS latency offsets and loop-cadence intervals) rather than drifting wall-clock timers.',
    resilience: 'Handles negative-offset wraparound cleanly across EOF boundaries and respects data/manual_stop.lock during intentional service stops.',
  },
  {
    id: 'serial_pico',
    layer: 'Layer 5 — Embedded Firmware',
    title: 'RP2040 USB CDC Firmware & Auto-Flasher',
    files: ['firmware/card_bridge/src/main.cpp', 'firmware/card_bridge/src/wiegand_tx.cpp', 'bin/avigilon_card_bridge_pico.uf2'],
    protocol: 'USB CDC 115200 8N1 JSON Protocol + 1200-Baud BOOTSEL Reset',
    summary: 'Parses newline-delimited JSON commands (PING, WIEGAND, OSDP_RAW) on Raspberry Pi Pico and bit-bangs microsecond pulses on GP2 (D0) and GP3 (D1) while keeping TinyUSB interrupts active.',
    resilience: '4000 ms RP2040 hardware watchdog serviced per bit (rp2040.wdt_reset()); automatic COM hot-plug reconnection and RPI-RP2 UF2 auto-flashing.',
  },
  {
    id: 'optocoupler',
    layer: 'Layer 6 — Physical Isolation',
    title: '8CH EL814 Optocoupler & Dual-Panel Bus',
    files: ['docs/HARDWARE_SETUP.md', 'web-ui/src/components/HelpGuideModal.tsx'],
    protocol: '5V Open-Collector Wiegand D0/D1 (100 us Pulse Width, 2000 us Interval)',
    summary: 'Optically isolates 3.3V RP2040 GPIO pins from 5V/12V access panel reader ports. Jumping GP2 -> O1+O3 and GP3 -> O2+O4 fires Avigilon Unity Access (MP1501) and Alta Access (OP-CR-SDC) simultaneously.',
    resilience: 'Leaving Pico VBUS and Pico GND disconnected from the optocoupler output bus maintains galvanic isolation between PC USB and panel power rails.',
  },
];

export default function InteractiveArchitectureExplorer(): React.ReactElement {
  const [selectedId, setSelectedId] = useState<string>(SUBSYSTEMS[0].id);
  const current = SUBSYSTEMS.find((s) => s.id === selectedId) ?? SUBSYSTEMS[0];

  return (
    <div className="interactive-explorer">
      <div style={{marginBottom: '0.75rem', fontSize: '0.9rem', color: '#94a3b8'}}>
        <strong>Interactive System Block Explorer:</strong> Click any architectural block below to inspect its protocols, source files, and self-recovery design.
      </div>
      <div className="explorer-grid">
        {SUBSYSTEMS.map((item) => (
          <button
            key={item.id}
            type="button"
            className={`explorer-node ${item.id === selectedId ? 'active' : ''}`}
            onClick={() => setSelectedId(item.id)}>
            <div style={{fontSize: '0.72rem', textTransform: 'uppercase', opacity: 0.8}}>{item.layer}</div>
            <div style={{fontWeight: 700, marginTop: '0.25rem', fontSize: '0.95rem'}}>{item.title}</div>
          </button>
        ))}
      </div>
      <div className="explorer-detail">
        <h4 style={{marginBottom: '0.35rem', color: '#38bdf8'}}>{current.title}</h4>
        <p style={{marginBottom: '0.5rem'}}><strong>Protocol / Interface:</strong> <code>{current.protocol}</code></p>
        <p style={{marginBottom: '0.5rem'}}>{current.summary}</p>
        <p style={{marginBottom: '0.5rem'}}><strong>Self-Recovery &amp; Isolation Design:</strong> {current.resilience}</p>
        <div style={{fontSize: '0.85rem', color: '#94a3b8'}}>
          <strong>Key Repository Paths:</strong>{' '}
          {current.files.map((f, idx) => (
            <span key={f}><code>{f}</code>{idx < current.files.length - 1 ? ', ' : ''}</span>
          ))}
        </div>
      </div>
    </div>
  );
}