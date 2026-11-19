import { useCallback, useEffect, useRef, useState } from 'react';
import { Activity, Cpu, Download, HardDrive, RefreshCw, Server, Settings, Terminal, Trash2, X } from 'lucide-react';

interface Props {
  open: boolean;
  onClose: () => void;
  onNotify: (msg: string) => void;
}

interface HostMetrics {
  timestamp_utc: string;
  cpu_count: number;
  ram_used_mb: number;
  ram_total_mb: number;
  ram_percent: number;
  disk_free_gb: number;
  disk_total_gb: number;
  cache_size_mb: number;
  media_size_mb: number;
  processes: Array<{ name: string; pid: number; memory_mb: number }>;
  services: { mode: string; mediamtx_state: string; orchestrator_state: string; overall: string; http_port: number; rtsp_port: number };
}

interface SettingsForm {
  http_port: number;
  rtsp_port: number;
  webrtc_port: number;
  mediamtx_api_port: number;
  onvif_enabled: boolean;
  preferred_lan_ip: string;
  preferred_com_port: string;
}

export function SystemSettingsModal({ open, onClose, onNotify }: Props) {
  const [tab, setTab] = useState<'logs' | 'perf' | 'network' | 'services'>('logs');
  const [logFilter, setLogFilter] = useState<string>('ALL');
  const [logs, setLogs] = useState<string[]>([]);
  const [autoScroll, setAutoScroll] = useState<boolean>(true);
  const [metrics, setMetrics] = useState<HostMetrics | null>(null);
  const [metricsError, setMetricsError] = useState<string | null>(null);
  const [downloadingZip, setDownloadingZip] = useState<boolean>(false);
  const [settings, setSettings] = useState<SettingsForm>({
    http_port: 8080, rtsp_port: 8554, webrtc_port: 8889, mediamtx_api_port: 9997,
    onvif_enabled: true, preferred_lan_ip: '', preferred_com_port: '',
  });
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const logBoxRef = useRef<HTMLPreElement | null>(null);

  const fetchLogs = useCallback(async () => {
    try {
      const res = await fetch(`/api/system/logs?limit=250&level=${encodeURIComponent(logFilter)}`);
      if (res.ok) {
        const data = await res.json();
        setLogs(data.lines ?? []);
      }
    } catch {
      // Ignore transient polling failures while services restart
    }
  }, [logFilter]);

  const fetchMetrics = useCallback(async () => {
    try {
      const res = await fetch('/api/system/metrics');
      if (res.ok) {
        setMetrics(await res.json());
        setMetricsError(null);
      } else {
        setMetricsError(`Metrics endpoint returned HTTP ${res.status}`);
      }
    } catch (err) {
      setMetricsError(err instanceof Error ? err.message : 'Unable to reach Orchestrator API');
    }
  }, []);

  useEffect(() => {
    if (!open) return;
    void fetchLogs();
    void fetchMetrics();
    void fetch('/api/system/settings')
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => { if (d?.saved) setSettings(d.saved); })
      .catch(() => {});
    const timer = window.setInterval(() => {
      void fetchLogs();
      void fetchMetrics();
    }, 2000);
    return () => window.clearInterval(timer);
  }, [open, fetchLogs, fetchMetrics]);

  useEffect(() => {
    if (autoScroll && logBoxRef.current) {
      logBoxRef.current.scrollTop = logBoxRef.current.scrollHeight;
    }
  }, [logs, autoScroll]);

  if (!open) return null;

  const downloadDiagnostics = async () => {
    setDownloadingZip(true);
    try {
      const res = await fetch('/api/system/diagnostic-bundle');
      if (!res.ok) {
        throw new Error(`HTTP ${res.status}`);
      }
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'avigilon-sim-diagnostics.zip';
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      onNotify('Diagnostic bundle downloaded (avigilon-sim-diagnostics.zip).');
    } catch (err) {
      onNotify(`Diagnostic download failed: ${err instanceof Error ? err.message : 'API unreachable'}`);
    } finally {
      setDownloadingZip(false);
    }
  };

  const savePorts = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusyAction('save');
    try {
      const res = await fetch('/api/system/settings', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(settings),
      });
      if (res.ok) onNotify('Settings saved. Restart services in the Services tab to apply new ports.');
    } finally { setBusyAction(null); }
  };

  const runSvc = async (act: string) => {
    setBusyAction(act);
    try {
      await fetch(`/api/system/services/${act}`, { method: 'POST' });
      onNotify(`Service '${act.toUpperCase()}' command dispatched.`);
    } finally { setBusyAction(null); }
  };

  return (
    <div style={{ position: 'fixed', inset: 0, background: 'rgba(2,6,23,0.82)', zIndex: 50, display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 16 }} onClick={onClose}>
      <div className="card" style={{ width: 'min(960px, 96vw)', maxHeight: '90vh', overflowY: 'auto' }} onClick={(e) => e.stopPropagation()}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <h2 style={{ margin: 0, display: 'flex', alignItems: 'center', gap: 8 }}><Settings size={16} color="#38bdf8" /> System Settings &amp; Live Diagnostics</h2>
          <button type="button" className="secondary" onClick={onClose}><X size={14} /> Close</button>
        </div>

        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <button type="button" className={tab === 'logs' ? '' : 'secondary'} onClick={() => setTab('logs')}><Terminal size={13} /> Live Console Logs</button>
          <button type="button" className={tab === 'perf' ? '' : 'secondary'} onClick={() => setTab('perf')}><Activity size={13} /> Performance Monitor</button>
          <button type="button" className={tab === 'network' ? '' : 'secondary'} onClick={() => setTab('network')}><Cpu size={13} /> Ports &amp; Network</button>
          <button type="button" className={tab === 'services' ? '' : 'secondary'} onClick={() => setTab('services')}><Server size={13} /> Services &amp; Maintenance</button>
        </div>

        {tab === 'logs' && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between' }}>
              <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                {[['ALL', 'All Logs'], ['WARN_ERR', 'Warnings & Errors'], ['STREAMS', 'Stream Workers'], ['BRIDGE', 'Hardware Bridge']].map(([k, lbl]) => (
                  <button key={k} type="button" className={logFilter === k ? '' : 'secondary'} onClick={() => setLogFilter(k)}>{lbl}</button>
                ))}
              </div>
              <div style={{ display: 'flex', gap: 6 }}>
                <button type="button" className="secondary" onClick={() => setAutoScroll((v) => !v)}>{autoScroll ? 'Auto-Scroll: ON' : 'Auto-Scroll: PAUSED'}</button>
                <button type="button" className="ok" disabled={downloadingZip} onClick={() => void downloadDiagnostics()}>
                  <Download size={13} /> {downloadingZip ? 'Bundling...' : 'Download Diagnostics (.zip)'}
                </button>
              </div>
            </div>
            <pre ref={logBoxRef} className="mono" style={{ background: '#020617', border: '1px solid #1e293b', borderRadius: 8, padding: 12, height: 340, overflowY: 'auto', fontSize: 11.5, lineHeight: 1.45, margin: 0 }}>
              {logs.length === 0 ? 'No log entries captured yet.' : logs.map((line, i) => (
                <div key={i} style={{ color: line.includes('[ERROR]') ? '#f87171' : line.includes('[WARNING]') ? '#fbbf24' : '#cbd5e1' }}>{line}</div>
              ))}
            </pre>
          </div>
        )}

        {tab === 'perf' && (
          !metrics ? (
            <div className="card" style={{ padding: 16 }}>
              <strong>{metricsError ? 'Telemetry Unavailable' : 'Collecting Host & Process Metrics...'}</strong>
              <div className="muted" style={{ marginTop: 4 }}>{metricsError ?? 'Querying CPU, system RAM, disk free space, and simulator worker memory...'}</div>
            </div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
              <div className="form-row">
                <div className="card"><strong>Host CPU Cores</strong><div className="mono" style={{ fontSize: 18 }}>{metrics.cpu_count} Logical Cores</div></div>
                <div className="card"><strong>System Memory</strong><div className="mono" style={{ fontSize: 18 }}>{metrics.ram_used_mb} / {metrics.ram_total_mb} MB ({metrics.ram_percent}%)</div></div>
                <div className="card"><strong><HardDrive size={13} /> Disk &amp; Cache</strong><div className="mono" style={{ fontSize: 14 }}>{metrics.disk_free_gb} GB free | Cache {metrics.cache_size_mb} MB</div></div>
              </div>
              <table>
                <thead><tr><th>Simulator Process</th><th>PID</th><th>Working Set RAM</th></tr></thead>
                <tbody>
                  {metrics.processes.length === 0 ? (
                    <tr><td colSpan={3} className="muted">No active simulator worker processes detected.</td></tr>
                  ) : metrics.processes.map((p) => (
                    <tr key={p.pid}><td className="mono">{p.name}</td><td className="mono">{p.pid}</td><td className="mono">{p.memory_mb} MB</td></tr>
                  ))}
                </tbody>
              </table>
            </div>
          )
        )}

        {tab === 'network' && (
          <form onSubmit={savePorts} style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            <div className="form-row">
              <label>Web UI HTTP Port<input type="number" value={settings.http_port} onChange={(e) => setSettings({ ...settings, http_port: Number(e.target.value) })} /></label>
              <label>RTSP Stream Port<input type="number" value={settings.rtsp_port} onChange={(e) => setSettings({ ...settings, rtsp_port: Number(e.target.value) })} /></label>
              <label>WebRTC Port<input type="number" value={settings.webrtc_port} onChange={(e) => setSettings({ ...settings, webrtc_port: Number(e.target.value) })} /></label>
              <label>MediaMTX API Port<input type="number" value={settings.mediamtx_api_port} onChange={(e) => setSettings({ ...settings, mediamtx_api_port: Number(e.target.value) })} /></label>
            </div>
            <div className="form-row">
              <label>Preferred LAN IP (Optional)<input placeholder="Auto-detect" value={settings.preferred_lan_ip} onChange={(e) => setSettings({ ...settings, preferred_lan_ip: e.target.value })} /></label>
              <label>Preferred Pico COM Port<input placeholder="Auto-discover VID:PID" value={settings.preferred_com_port} onChange={(e) => setSettings({ ...settings, preferred_com_port: e.target.value })} /></label>
              <label>ONVIF Discovery (UDP 3702)<select value={settings.onvif_enabled ? '1' : '0'} onChange={(e) => setSettings({ ...settings, onvif_enabled: e.target.value === '1' })}><option value="1">Enabled</option><option value="0">Disabled</option></select></label>
            </div>
            <button type="submit" disabled={busyAction === 'save'}>{busyAction === 'save' ? 'Saving...' : 'Save Network & Port Settings'}</button>
          </form>
        )}

        {tab === 'services' && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            <div className="card">
              <strong>Runtime Mode: {metrics?.services.mode.toUpperCase() ?? 'LOADING'}</strong>
              <div className="mono">MediaMTX: {metrics?.services.mediamtx_state ?? '...'} | Orchestrator: {metrics?.services.orchestrator_state ?? '...'}</div>
            </div>
            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
              <button type="button" className="ok" disabled={busyAction !== null} onClick={() => runSvc('start')}><RefreshCw size={13} /> Start Services</button>
              <button type="button" disabled={busyAction !== null} onClick={() => runSvc('restart')}><RefreshCw size={13} /> Restart All Services</button>
              <button type="button" className="danger" disabled={busyAction !== null} onClick={() => runSvc('stop')}>Stop Services</button>
              <button type="button" className="secondary" disabled={busyAction !== null} onClick={async () => {
                setBusyAction('purge');
                try {
                  const r = await fetch('/api/system/cache/purge', { method: 'POST' });
                  const d = await r.json();
                  onNotify(`Purged ${d.removed_files ?? 0} cached normalized TS file(s).`);
                  void fetchMetrics();
                } finally { setBusyAction(null); }
              }}><Trash2 size={13} /> Purge Transcode Cache ({metrics?.cache_size_mb ?? 0} MB)</button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}