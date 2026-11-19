import { useCallback, useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { Copy, Plus, RefreshCw, Trash2, Upload, Video } from 'lucide-react';
import { BridgeStatusBar } from './components/BridgeStatusBar';
import { HelpGuideModal } from './components/HelpGuideModal';
import { TimelineEditor } from './components/TimelineEditor';
import type {
  AuditRecord,
  BridgeTelemetry, PicoFlashTelemetry,
  CredentialFormat,
  PanelTarget,
  ScheduledEvent,
  StreamItem,
  WatchdogStatus,
  WorkerSnapshot,
} from './types';

export function App() {
  const [streams, setStreams] = useState<StreamItem[]>([]);
  const [selectedStreamId, setSelectedStreamId] = useState<string>('');
  const [targets, setTargets] = useState<PanelTarget[]>([]);
  const [events, setEvents] = useState<ScheduledEvent[]>([]);
  const [audit, setAudit] = useState<AuditRecord[]>([]);
  const [mediaFiles, setMediaFiles] = useState<string[]>([]);
  const [bridge, setBridge] = useState<BridgeTelemetry | null>(null);
  const [flasher, setFlasher] = useState<PicoFlashTelemetry | null>(null);
  const [flashing, setFlashing] = useState<boolean>(false);
  const [infoBanner, setInfoBanner] = useState<string | null>(null);
  const [watchdog, setWatchdog] = useState<WatchdogStatus | null>(null);
  const [liveWorkers, setLiveWorkers] = useState<Record<string, WorkerSnapshot>>({});
  const [errorBanner, setErrorBanner] = useState<string | null>(null);
  const [helpOpen, setHelpOpen] = useState<boolean>(false);
  const [activePorts, setActivePorts] = useState<{ http_port: number; rtsp_port: number }>({ http_port: 8080, rtsp_port: 8554 });

  const [newSlug, setNewSlug] = useState('cam1');
  const [newName, setNewName] = useState('Main Lobby Door');
  const [newVideo, setNewVideo] = useState('');

  const refreshAll = useCallback(async () => {
    try {
      const [sRes, tRes, eRes, aRes, mRes] = await Promise.all([
        fetch('/api/streams'),
        fetch('/api/targets'),
        fetch('/api/events'),
        fetch('/api/audit?limit=40'),
        fetch('/api/media-files'),
      ]);
      const [sData, tData, eData, aData, mData] = await Promise.all([
        sRes.json(),
        tRes.json(),
        eRes.json(),
        aRes.json(),
        mRes.json(),
      ]);
      setStreams(sData);
      setTargets(tData);
      setEvents(eData);
      setAudit(aData);
      const files = (mData as Array<{ filename: string }>).map((f) => f.filename);
      setMediaFiles(files);
      if (files.length > 0) setNewVideo((prev) => prev || files[0]);
      if (sData.length > 0) {
        setSelectedStreamId((prev) => (sData.some((s: StreamItem) => s.id === prev) ? prev : sData[0].id));
      }
      setErrorBanner(null);
    } catch (err) {
      setErrorBanner(String(err));
    }
  }, []);

  useEffect(() => {
    void refreshAll();
  }, [refreshAll]);

  useEffect(() => {
    const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const ws = new WebSocket(`${proto}//${window.location.host}/ws/telemetry`);
    ws.onmessage = (msg) => {
      try {
        const data = JSON.parse(msg.data);
        if (data.type === 'telemetry') {
          setBridge(data.bridge);
          if (data.flasher) setFlasher(data.flasher);
          if (data.ports) setActivePorts(data.ports);
          setWatchdog(data.watchdog);
          const map: Record<string, WorkerSnapshot> = {};
          for (const w of data.streams as WorkerSnapshot[]) {
            map[w.stream_slug] = w;
          }
          setLiveWorkers(map);
        } else if (data.type === 'trigger_audit') {
          setAudit((prev) => [data.record as AuditRecord, ...prev.slice(0, 39)]);
        }
      } catch {
        // Ignore transient parse error
      }
    };
    return () => ws.close();
  }, []);

  const handleUploadVideo = async (file: File) => {
    const form = new FormData();
    form.append('file', file);
    const res = await fetch('/api/media-files/upload', { method: 'POST', body: form });
    if (!res.ok) {
      setErrorBanner(await res.text());
      return;
    }
    const uploaded = await res.json();
    setNewVideo(uploaded.filename);
    await refreshAll();
  };

  const handleCreateStream = async (e: FormEvent) => {
    e.preventDefault();
    if (!newVideo) return;
    const res = await fetch('/api/streams', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ slug: newSlug.trim(), name: newName.trim(), video_path: newVideo, enabled: true }),
    });
    if (!res.ok) {
      setErrorBanner(await res.text());
      return;
    }
    const created = await res.json();
    setSelectedStreamId(created.id);
    setNewSlug(`cam${streams.length + 2}`);
    await refreshAll();
  };

  const activeStream = streams.find((s) => s.id === selectedStreamId) ?? null;

  return (
    <div className="container">
      <HelpGuideModal open={helpOpen} onClose={() => setHelpOpen(false)} httpPort={activePorts.http_port} rtspPort={activePorts.rtsp_port} />
      <BridgeStatusBar
        bridge={bridge}
        flasher={flasher}
        flashing={flashing}
        onProgramPico={async () => {
          setFlashing(true);
          setErrorBanner(null);
          try {
            const res = await fetch('/api/bridge/flash', { method: 'POST' });
            const body = await res.json();
            if (!res.ok) {
              setErrorBanner(body.detail ?? 'Failed to program Pico');
            } else {
              setFlasher(body);
              setInfoBanner(body.last_message ?? 'Pico programmed successfully!');
            }
          } catch (err) {
            setErrorBanner(String(err));
          } finally {
            setFlashing(false);
          }
        }}
        onToggleAutoFlash={async (enabled) => {
          await fetch('/api/bridge/auto-flash', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ enabled }),
          });
        }}
        watchdog={watchdog}
        onToggleDryRun={async (enabled) => {
          await fetch('/api/bridge/dry-run', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ enabled }),
          });
        }}
        onExportScenario={async () => {
          const res = await fetch('/api/scenario/export');
          const blob = new Blob([await res.text()], { type: 'application/json' });
          const a = document.createElement('a');
          a.href = URL.createObjectURL(blob);
          a.download = 'avigilon-simulator-scenario.json';
          a.click();
        }}
        onOpenHelp={() => setHelpOpen(true)}
        onImportScenario={async (file) => {
          const text = await file.text();
          await fetch('/api/scenario/import', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: text,
          });
          await refreshAll();
        }}
      />

      {infoBanner && (
        <div className="pill ok" style={{ borderRadius: 8, padding: '10px 14px' }}>
          {infoBanner}
        </div>
      )}
      {errorBanner && (
        <div className="pill err" style={{ borderRadius: 8, padding: '10px 14px' }}>
          {errorBanner}
        </div>
      )}

      <div className="grid-main">
        <aside className="card">
          <h2>
            <span>RTSP Video Streams</span>
            <Video size={15} />
          </h2>

          <label style={{ cursor: 'pointer' }}>
            Upload Local Video to Media Library
            <span className="pill" style={{ justifyContent: 'center', padding: '8px', cursor: 'pointer' }}>
              <Upload size={14} /> Choose MP4 / MKV File
            </span>
            <input
              type="file"
              accept="video/*"
              style={{ display: 'none' }}
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) void handleUploadVideo(f);
                e.target.value = '';
              }}
            />
          </label>

          <form onSubmit={handleCreateStream} style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            <div className="form-row">
              <label>
                RTSP Slug
                <input value={newSlug} onChange={(e) => setNewSlug(e.target.value)} required />
              </label>
              <label>
                Camera Name
                <input value={newName} onChange={(e) => setNewName(e.target.value)} required />
              </label>
            </div>
            <label>
              Media File
              <select value={newVideo} onChange={(e) => setNewVideo(e.target.value)}>
                {mediaFiles.length === 0 && <option value="">Upload a video above first</option>}
                {mediaFiles.map((f) => (
                  <option key={f} value={f}>{f}</option>
                ))}
              </select>
            </label>
            <button type="submit" disabled={!newVideo}>
              <Plus size={14} /> Add &amp; Start RTSP Stream
            </button>
          </form>

          <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            {streams.map((s) => {
              const w = liveWorkers[s.slug] ?? s.worker;
              return (
                <div
                  key={s.id}
                  className={`stream-item ${s.id === activeStream?.id ? 'active' : ''}`}
                  onClick={() => setSelectedStreamId(s.id)}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <strong>{s.name}</strong>
                    <span className={`pill ${w?.state === 'running' ? 'ok' : 'warn'}`}>
                      {w?.state ?? 'stopped'}
                    </span>
                  </div>
                  <div className="mono" style={{ color: 'var(--muted)', wordBreak: 'break-all' }}>{s.rtsp_url}</div>
                  <div style={{ display: 'flex', gap: 6 }}>
                    <button
                      type="button"
                      className="secondary"
                      onClick={(e) => {
                        e.stopPropagation();
                        void navigator.clipboard.writeText(s.rtsp_url);
                      }}
                    >
                      <Copy size={12} /> Copy URL
                    </button>
                    <button
                      type="button"
                      className="secondary"
                      onClick={(e) => {
                        e.stopPropagation();
                        void fetch(`/api/streams/${s.id}/restart`, { method: 'POST' });
                      }}
                    >
                      <RefreshCw size={12} />
                    </button>
                    <button
                      type="button"
                      className="danger"
                      onClick={(e) => {
                        e.stopPropagation();
                        void fetch(`/api/streams/${s.id}`, { method: 'DELETE' }).then(() => refreshAll());
                      }}
                    >
                      <Trash2 size={12} />
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        </aside>

        <section style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
          {activeStream ? (
            <TimelineEditor
              stream={activeStream}
              liveWorker={liveWorkers[activeStream.slug]}
              targets={targets}
              events={events.filter((ev) => ev.stream_id === activeStream.id)}
              onCreateEvent={async (payload) => {
                const res = await fetch('/api/events', {
                  method: 'POST',
                  headers: { 'Content-Type': 'application/json' },
                  body: JSON.stringify(payload),
                });
                if (!res.ok) setErrorBanner(await res.text());
                await refreshAll();
              }}
              onDeleteEvent={async (eventId) => {
                await fetch(`/api/events/${eventId}`, { method: 'DELETE' });
                await refreshAll();
              }}
              onFireEventNow={async (eventId) => {
                await fetch(`/api/events/${eventId}/fire`, { method: 'POST' });
              }}
              onFireManual={async (payload: {
                panel_target_id: string;
                credential_format: CredentialFormat;
                facility_code: number;
                card_number: number;
                raw_hex: string | null;
              }) => {
                await fetch('/api/trigger/manual', {
                  method: 'POST',
                  headers: { 'Content-Type': 'application/json' },
                  body: JSON.stringify(payload),
                });
              }}
            />
          ) : (
            <div className="card">
              <h2>No Stream Selected</h2>
              <p style={{ color: 'var(--muted)' }}>
                Upload an MP4/MKV file on the left and start an RTSP stream to begin programming card read events.
              </p>
            </div>
          )}

          <div className="card">
            <h2>Live Simulated Card Read Audit Log</h2>
            <table>
              <thead>
                <tr>
                  <th>Time (UTC)</th>
                  <th>Stream</th>
                  <th>Access Panel / Reader</th>
                  <th>Protocol</th>
                  <th>Credential</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {audit.map((row, idx) => (
                  <tr key={row.id ?? idx}>
                    <td className="mono">{row.fired_at}</td>
                    <td className="mono">{row.stream_slug}</td>
                    <td>{row.panel_target_name}</td>
                    <td className="mono">{row.protocol}</td>
                    <td className="mono">{row.credential_summary}</td>
                    <td>
                      <span className={`pill ${row.status === 'SENT' ? 'ok' : row.status === 'DRY_RUN' ? 'warn' : 'err'}`}>
                        {row.status}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </div>
    </div>
  );
}

export default App;