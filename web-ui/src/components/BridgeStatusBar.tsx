import { Activity, BookOpen, Cpu, Download, ShieldAlert, Upload } from 'lucide-react';
import type { BridgeTelemetry, WatchdogStatus } from '../types';

interface Props {
  bridge: BridgeTelemetry | null;
  watchdog: WatchdogStatus | null;
  onToggleDryRun: (enabled: boolean) => void;
  onExportScenario: () => void;
  onImportScenario: (file: File) => void;
  onOpenHelp: () => void;
}

export function BridgeStatusBar({
  bridge,
  watchdog,
  onToggleDryRun,
  onExportScenario,
  onImportScenario,
  onOpenHelp,
}: Props) {
  const bridgeOk = Boolean(bridge?.connected || bridge?.dry_run);
  return (
    <header className="topbar">
      <div className="brand">
        <Cpu size={20} color="#3b82f6" />
        <span>Avigilon RTSP &amp; Access Control Simulator</span>
      </div>
      <div className="badges">
        <span
          className={`pill ${watchdog?.mediamtx_reachable ? 'ok' : 'err'}`}
          title="Local MediaMTX RTSP/WebRTC broker status. Automatically started and supervised by the simulator."
        >
          <Activity size={14} />
          MediaMTX: {watchdog?.mediamtx_reachable ? `ONLINE (${watchdog.active_paths} paths)` : 'OFFLINE'}
        </span>
        <span
          className={`pill ${bridge?.dry_run ? 'warn' : bridgeOk ? 'ok' : 'err'}`}
          title="USB Serial connection to the RP2040 Raspberry Pi Pico card bridge. Enable Dry-Run to test without hardware."
        >
          <ShieldAlert size={14} />
          {bridge?.dry_run
            ? 'DRY-RUN MODE'
            : bridge?.connected
              ? `Bridge: ${bridge.port} (${bridge.firmware_version ?? 'RP2040'})`
              : 'Bridge: DISCONNECTED'}
        </span>
        <button
          type="button"
          className={bridge?.dry_run ? 'ok' : 'secondary'}
          onClick={() => onToggleDryRun(!bridge?.dry_run)}
        >
          {bridge?.dry_run ? 'Disable Dry-Run' : 'Enable Dry-Run'}
        </button>
        <button type="button" className="secondary" onClick={onExportScenario}>
          <Download size={14} /> Export JSON
        </button>
        <label style={{ cursor: 'pointer', flexDirection: 'row', alignItems: 'center' }}>
          <span className="pill" style={{ cursor: 'pointer' }}>
            <Upload size={14} /> Import JSON
          </span>
          <input
            type="file"
            accept=".json"
            style={{ display: 'none' }}
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) onImportScenario(f);
              e.target.value = '';
            }}
          />
        </label>
        <button type="button" onClick={onOpenHelp}>
          <BookOpen size={14} /> Setup &amp; User Guide
        </button>
      </div>
    </header>
  );
}