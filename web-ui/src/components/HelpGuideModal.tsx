import { useState } from 'react';
import { BookOpen, X } from 'lucide-react';

interface Props {
  open: boolean;
  onClose: () => void;
  rtspPort?: number;
  httpPort?: number;
}

export function HelpGuideModal({ open, onClose, rtspPort = 8554, httpPort = 8080 }: Props) {
  const [tab, setTab] = useState<'quickstart' | 'status' | 'hardware' | 'vms' | 'scenarios'>('quickstart');
  if (!open) return null;

  return (
    <div
      style={{
        position: 'fixed', inset: 0, background: 'rgba(5, 8, 15, 0.82)', zIndex: 1000,
        display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 16,
      }}
      onClick={onClose}
    >
      <div
        className="card"
        style={{ maxWidth: 880, width: '100%', maxHeight: '88vh', overflowY: 'auto', padding: 20 }}
        onClick={(e) => e.stopPropagation()}
      >
        <h2>
          <span style={{ display: 'inline-flex', alignItems: 'center', gap: 8, color: '#e6edf7' }}>
            <BookOpen size={16} color="#3b82f6" /> Operator &amp; Integration Guide
          </span>
          <button type="button" className="secondary" onClick={onClose}><X size={14} /> Close</button>
        </h2>

        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
          <button type="button" className={tab === 'quickstart' ? '' : 'secondary'} onClick={() => setTab('quickstart')}>1. Quick Start &amp; Timeline</button>
          <button type="button" className={tab === 'status' ? '' : 'secondary'} onClick={() => setTab('status')}>2. Status Indicators &amp; Ports</button>
          <button type="button" className={tab === 'hardware' ? '' : 'secondary'} onClick={() => setTab('hardware')}>3. Pico Hardware &amp; Wiring</button>
          <button type="button" className={tab === 'vms' ? '' : 'secondary'} onClick={() => setTab('vms')}>4. Avigilon Unity &amp; Alta VMS</button>
          <button type="button" className={tab === 'scenarios' ? '' : 'secondary'} onClick={() => setTab('scenarios')}>5. Export / Import JSON</button>
        </div>

        {tab === 'quickstart' && (
          <div style={{ lineHeight: 1.6, color: '#cbd5e1' }}>
            <h3>Step 1: Add &amp; Start an RTSP Stream</h3>
            <ol>
              <li>Click <strong>Choose MP4 / MKV File</strong> on the left to upload a surveillance video clip.</li>
              <li>Enter an <strong>RTSP Slug</strong> (e.g., <code>cam1</code>) and <strong>Camera Name</strong>, then click <strong>Add &amp; Start RTSP Stream</strong>.</li>
              <li>The simulator automatically transcodes the clip into a seamless constant-FPS H.264 MPEG-TS loop so Unity/Alta never drop offline.</li>
            </ol>
            <h3>Step 2: Program Presentation-Timestamp (PTS) Card Reads</h3>
            <ol>
              <li>Scrub the video or use <strong>-1f / +1f</strong> to find the exact frame where a badge is presented.</li>
              <li>Click <strong>Capture Frame</strong>, select your target panel (<strong>Mercury MP1501</strong> or <strong>Avigilon OP-CR-SDC</strong>), choose the Wiegand/OSDP credential format, and click <strong>Add Trigger</strong>.</li>
              <li>Use <strong>VMS Offset (ms)</strong> (e.g., <code>-250</code>) to align panel events with VMS RTSP buffer latency.</li>
            </ol>
          </div>
        )}

        {tab === 'status' && (
          <div style={{ lineHeight: 1.6, color: '#cbd5e1' }}>
            <h3>Top Status Bar Explained</h3>
            <ul>
              <li><strong>MediaMTX: ONLINE / OFFLINE</strong> — Indicates whether the local RTSP/WebRTC broker (<code>bin\mediamtx.exe</code>) is active. The orchestrator automatically launches and supervises MediaMTX on startup.</li>
              <li><strong>Bridge: CONNECTED / DISCONNECTED</strong> — Indicates whether the Raspberry Pi Pico H (RP2040) USB card bridge is plugged in.</li>
              <li><strong>DRY-RUN MODE</strong> — Click <strong>Enable Dry-Run</strong> in the top bar to test scheduled and manual badge reads in software and view them in the Audit Log without physical Pico hardware connected.</li>
            </ul>
            <h3>Active Dynamic Ports</h3>
            <p className="mono">Web UI / API: TCP {httpPort} | RTSP Server: TCP {rtspPort}</p>
            <p>If default port <code>8554</code> is already used by Avigilon <code>MediaGatewayService</code>, the simulator automatically shifts RTSP to <code>8555</code> and updates all stream URLs and firewall rules.</p>
          </div>
        )}

        {tab === 'hardware' && (
          <div style={{ lineHeight: 1.6, color: '#cbd5e1' }}>
            <h3>Programming the Raspberry Pi Pico (Automatic &amp; One-Click)</h3>
            <ol>
              <li><strong>Zero-Touch Auto-Flash (Default)</strong>: With <strong>Auto-Flash: ON</strong> in the top bar, plug a brand-new Pico into USB (or hold <strong>BOOTSEL</strong> while plugging in). The simulator detects <code>RPI-RP2</code> and flashes <code>avigilon_card_bridge_pico.uf2</code> automatically.</li>
              <li><strong>One-Click Program Pico Button</strong>: Click <strong>Program Pico</strong> in the top bar at any time to reboot an active Pico into <code>BOOTSEL</code> mode over USB and push the firmware automatically.</li>
            </ol>

            <h3>Dual-Panel Isolated Wiegand Wiring (Unity Access + Alta Access)</h3>
            <p>
              Using standard 6-conductor reader cable (<strong>Red, Black, White, Green, Brown, Blue</strong>) with a GeeekPi Screw Terminal Expansion Board and an 8-Channel EL814 Optocoupler Isolation Module (<code>NPN/PNP &rarr; NPN</code>). A single <strong>Channel 1</strong> trigger fires both systems simultaneously on the same timestamp while keeping the Pico optically isolated from both panels (recommended Pulse Width: <strong>100 &mu;s</strong>).
            </p>
            <pre
              className="mono"
              style={{
                background: '#080d18',
                border: '1px solid #1e293b',
                borderRadius: 6,
                padding: 12,
                fontSize: 12,
                lineHeight: 1.6,
                overflowX: 'auto',
                color: '#e2e8f0',
              }}
            >{`--- 1. CONTROL SIDE: GeeekPi Pico Board > 8CH Optocoupler Input (Top) ---
Pico 3V3 > Octo COM (top)
Pico GP2 (Reader 1 D0) > Octo O1 (IN 01) AND jumper to Octo O3 (IN 03)
Pico GP3 (Reader 1 D1) > Octo O2 (IN 02) AND jumper to Octo O4 (IN 04)
Pico VBUS > Disconnected (leave empty)
Pico GND > Disconnected (leave empty)

--- 2. FIELD SIDE A: Optocoupler Output (Bottom) > Avigilon Unity Access ---
Octo VCC (bottom) > Disconnected (leave empty)
Octo GND (bottom) > Unity Access Reader Ground [Black Wire]
Octo OUT 01 (bottom) > Unity Access D0 [Green Wire]
Octo OUT 02 (bottom) > Unity Access D1 [White Wire]
Unity Access VO / +12V [Red Wire] > Disconnected (leave empty & tape off)
Unity Access LED / Buzzer [Brown & Blue Wires] > Disconnected (leave empty)

--- 3. FIELD SIDE B: Optocoupler Output (Bottom) > Avigilon Alta Access ---
Octo GND (bottom) > Alta Access Reader Ground [Black Wire]
Octo OUT 03 (bottom) > Alta Access D0 [Green Wire]
Octo OUT 04 (bottom) > Alta Access D1 [White Wire]
Alta Access +12V [Red Wire] > Disconnected (leave empty & tape off)
Alta Access LED / Buzzer [Brown & Blue Wires] > Disconnected (leave empty)`}</pre>
            <p style={{ fontSize: 12, color: '#94a3b8' }}>
              <strong>Note:</strong> Never connect the panel&apos;s +12V / VO reader power wire (<strong>Red</strong>) to the Pico or optocoupler board. For single-panel setups, omit the <code>O3</code> / <code>O4</code> jumpers and Field Side B connections.
            </p>
          </div>
        )}

        {tab === 'vms' && (
          <div style={{ lineHeight: 1.6, color: '#cbd5e1' }}>
            <h3>Avigilon Unity Video</h3>
            <ol>
              <li>Open <strong>Site Setup &rarr; Connect/Disconnect Devices &rarr; Find Device</strong>.</li>
              <li>Select <strong>Generic RTSP</strong> (or <strong>ONVIF</strong> if UDP 3702 is free), paste the LAN <code>rtsp://</code> URL from the stream card, choose <strong>TCP</strong> transport, and connect.</li>
              <li>Link the camera to your MP1501 or OP-CR-SDC door in Unity Access / ACM to bookmark badge events on the timeline.</li>
            </ol>
            <h3>Avigilon Alta Video (Cloud)</h3>
            <ol>
              <li>In the <strong>Alta Cloud Connector</strong> console, add a <strong>Manual / Generic RTSP</strong> camera using the host LAN RTSP URL (<code>H.264 / TCP</code>).</li>
              <li>Associate the camera with your OP-CR-SDC entry in Alta Access Control.</li>
            </ol>
          </div>
        )}

        {tab === 'scenarios' && (
          <div style={{ lineHeight: 1.6, color: '#cbd5e1' }}>
            <h3>Export JSON (Save Portable Scenario)</h3>
            <ol>
              <li>Click <strong>Export JSON</strong> in the top bar to download <code>avigilon-simulator-scenario.json</code>.</li>
              <li>The file captures all configured <strong>streams</strong> (slugs, names, FPS/GOP settings, and <code>video_path</code> filenames), <strong>panel_targets</strong> (MP1501 / OP-CR-SDC reader ports and Wiegand/OSDP settings), and <strong>events</strong> (exact PTS timestamps, latency offsets, facility codes, and card numbers).</li>
              <li><strong>Important:</strong> Raw <code>.mp4</code>/<code>.mkv</code> video binaries are not embedded inside the JSON—keep your video clips alongside the exported JSON when sharing across machines.</li>
            </ol>
            <h3>Import JSON (Restore or Share Scenario)</h3>
            <ol>
              <li>Ensure the referenced <code>.mp4</code>/<code>.mkv</code> video files are uploaded via <strong>Choose MP4 / MKV File</strong> (or placed in <code>media_library\</code>).</li>
              <li>Click <strong>Import JSON</strong> in the top bar and choose your <code>.json</code> scenario file.</li>
              <li>All streams, reader targets, and timeline triggers upsert atomically into SQLite, hot-reload the scheduler, and start any enabled streams automatically.</li>
            </ol>
          </div>
        )}
      </div>
    </div>
  );
}