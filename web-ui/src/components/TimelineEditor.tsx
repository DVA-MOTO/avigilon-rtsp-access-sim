import { useRef, useState } from 'react';
import type { FormEvent } from 'react';
import { Crosshair, Play, Plus, Trash2, Zap } from 'lucide-react';
import type { CredentialFormat, PanelTarget, ScheduledEvent, StreamItem, WorkerSnapshot } from '../types';

interface Props {
  stream: StreamItem;
  liveWorker: WorkerSnapshot | undefined;
  targets: PanelTarget[];
  events: ScheduledEvent[];
  onCreateEvent: (payload: Omit<ScheduledEvent, 'id'>) => Promise<void>;
  onDeleteEvent: (eventId: string) => Promise<void>;
  onFireEventNow: (eventId: string) => Promise<void>;
  onFireManual: (payload: {
    panel_target_id: string;
    credential_format: CredentialFormat;
    facility_code: number;
    card_number: number;
    raw_hex: string | null;
  }) => Promise<void>;
}

function formatMs(ms: number): string {
  const clamped = Math.max(0, Math.round(ms));
  const mins = Math.floor(clamped / 60000);
  const secs = Math.floor((clamped % 60000) / 1000);
  const rem = clamped % 1000;
  return `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}.${String(rem).padStart(3, '0')}`;
}

export function TimelineEditor({
  stream,
  liveWorker,
  targets,
  events,
  onCreateEvent,
  onDeleteEvent,
  onFireEventNow,
  onFireManual,
}: Props) {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const [scrubMs, setScrubMs] = useState<number>(0);
  const [label, setLabel] = useState<string>('Badge Read');
  const [targetId, setTargetId] = useState<string>(targets[0]?.id ?? '');
  const [format, setFormat] = useState<CredentialFormat>('WIEGAND_26');
  const [facilityCode, setFacilityCode] = useState<number>(100);
  const [cardNumber, setCardNumber] = useState<number>(12345);
  const [rawHex, setRawHex] = useState<string>('');
  const [offsetMs, setOffsetMs] = useState<number>(0);
  const [loopInterval, setLoopInterval] = useState<number>(1);

  const effectiveTargetId = targetId || targets[0]?.id || '';
  const durationMs = Math.max(1, stream.duration_ms || 10000);
  const livePtsMs = liveWorker?.current_pts_ms ?? 0;

  const seekToMs = (ms: number) => {
    const clamped = Math.max(0, Math.min(durationMs, Math.round(ms)));
    setScrubMs(clamped);
    if (videoRef.current) {
      videoRef.current.pause();
      videoRef.current.currentTime = clamped / 1000;
    }
  };

  const handleCaptureFrame = () => {
    if (videoRef.current) {
      setScrubMs(Math.round(videoRef.current.currentTime * 1000));
    }
  };

  const handleAddEvent = async (e: FormEvent) => {
    e.preventDefault();
    if (!effectiveTargetId) return;
    await onCreateEvent({
      stream_id: stream.id,
      panel_target_id: effectiveTargetId,
      label: label.trim() || 'Badge Read',
      trigger_pts_ms: scrubMs,
      latency_offset_ms: offsetMs,
      credential_format: format,
      facility_code: facilityCode,
      card_number: cardNumber,
      raw_hex: format === 'RAW_HEX' ? rawHex.trim() : null,
      loop_interval: loopInterval,
      enabled: true,
    });
  };

  return (
    <div className="card">
      <h2>
        <span>Timeline Scrubber &amp; Event Programmer — {stream.name}</span>
        <span className="mono" style={{ color: '#34d399' }}>
          LIVE RTSP PTS: {formatMs(livePtsMs)} (Loop #{liveWorker?.loop_count ?? 0})
        </span>
      </h2>

      <video
        ref={videoRef}
        key={stream.id}
        className="video-box"
        controls
        muted
        src={`/api/streams/${stream.id}/preview.mp4`}
        onTimeUpdate={() => {
          if (videoRef.current) {
            setScrubMs(Math.round(videoRef.current.currentTime * 1000));
          }
        }}
      />

      <div
        className="timeline-bar"
        title="Click anywhere on the timeline bar to seek"
        onClick={(e) => {
          const rect = e.currentTarget.getBoundingClientRect();
          const ratio = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
          seekToMs(ratio * durationMs);
        }}
      >
        <div className="timeline-live" style={{ left: `${(livePtsMs / durationMs) * 100}%` }} />
        <div className="timeline-scrub" style={{ left: `${(scrubMs / durationMs) * 100}%` }} />
        {events.map((ev) => (
          <div
            key={ev.id}
            className="timeline-pin"
            title={`${ev.label} @ ${formatMs(ev.trigger_pts_ms)}`}
            style={{ left: `${(ev.trigger_pts_ms / durationMs) * 100}%` }}
          />
        ))}
      </div>

      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, alignItems: 'center' }}>
        <button type="button" className="secondary" onClick={handleCaptureFrame}>
          <Crosshair size={14} /> Capture Frame ({formatMs(scrubMs)})
        </button>
        <button type="button" className="secondary" onClick={() => seekToMs(scrubMs - 100)}>-100ms</button>
        <button type="button" className="secondary" onClick={() => seekToMs(scrubMs - 33)}>-1f</button>
        <button type="button" className="secondary" onClick={() => seekToMs(scrubMs + 33)}>+1f</button>
        <button type="button" className="secondary" onClick={() => seekToMs(scrubMs + 100)}>+100ms</button>
        <button
          type="button"
          className="ok"
          onClick={() =>
            onFireManual({
              panel_target_id: effectiveTargetId,
              credential_format: format,
              facility_code: facilityCode,
              card_number: cardNumber,
              raw_hex: format === 'RAW_HEX' ? rawHex.trim() : null,
            })
          }
        >
          <Zap size={14} /> Fire Card Now (Bench Test)
        </button>
      </div>

      <form onSubmit={handleAddEvent} style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
        <div className="form-row">
          <label>
            Event Label
            <input value={label} onChange={(e) => setLabel(e.target.value)} required />
          </label>
          <label>
            Target Access Panel / Reader
            <select value={effectiveTargetId} onChange={(e) => setTargetId(e.target.value)}>
              {targets.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.name}
                </option>
              ))}
            </select>
          </label>
          <label>
            Trigger PTS (ms)
            <input type="number" min={0} max={durationMs} value={scrubMs} onChange={(e) => setScrubMs(Number(e.target.value))} />
          </label>
          <label>
            VMS Offset (ms)
            <input type="number" min={-10000} max={10000} value={offsetMs} onChange={(e) => setOffsetMs(Number(e.target.value))} />
          </label>
        </div>

        <div className="form-row">
          <label>
            Credential Format
            <select value={format} onChange={(e) => setFormat(e.target.value as CredentialFormat)}>
              <option value="WIEGAND_26">26-Bit H10301</option>
              <option value="WIEGAND_34">34-Bit Standard</option>
              <option value="WIEGAND_35_CORP1000">35-Bit Corporate 1000</option>
              <option value="WIEGAND_37_H10302">37-Bit H10302</option>
              <option value="WIEGAND_37_H10304">37-Bit H10304</option>
              <option value="RAW_HEX">Raw Hex Bitstream</option>
            </select>
          </label>
          {format !== 'RAW_HEX' ? (
            <>
              <label>
                Facility Code
                <input type="number" min={0} value={facilityCode} onChange={(e) => setFacilityCode(Number(e.target.value))} />
              </label>
              <label>
                Card Number
                <input type="number" min={0} value={cardNumber} onChange={(e) => setCardNumber(Number(e.target.value))} />
              </label>
            </>
          ) : (
            <label>
              Raw Hex Payload
              <input placeholder="DEADBEEF01" value={rawHex} onChange={(e) => setRawHex(e.target.value)} required />
            </label>
          )}
          <label>
            Every N Loops
            <input type="number" min={1} max={1000} value={loopInterval} onChange={(e) => setLoopInterval(Number(e.target.value))} />
          </label>
          <div style={{ display: 'flex', alignItems: 'flex-end' }}>
            <button type="submit" style={{ width: '100%', justifyContent: 'center' }}>
              <Plus size={15} /> Add Trigger @ {formatMs(scrubMs)}
            </button>
          </div>
        </div>
      </form>

      <table>
        <thead>
          <tr>
            <th>PTS</th>
            <th>Offset</th>
            <th>Label</th>
            <th>Target Controller</th>
            <th>Credential</th>
            <th>Cadence</th>
            <th>Actions</th>
          </tr>
        </thead>
        <tbody>
          {events.length === 0 ? (
            <tr>
              <td colSpan={7} style={{ color: 'var(--muted)' }}>
                No timestamp triggers configured for this stream yet.
              </td>
            </tr>
          ) : (
            events.map((ev) => {
              const tgt = targets.find((t) => t.id === ev.panel_target_id);
              return (
                <tr key={ev.id}>
                  <td className="mono">{formatMs(ev.trigger_pts_ms)}</td>
                  <td className="mono">{ev.latency_offset_ms >= 0 ? `+${ev.latency_offset_ms}` : ev.latency_offset_ms}ms</td>
                  <td>{ev.label}</td>
                  <td>{tgt?.name ?? ev.panel_target_id}</td>
                  <td className="mono">
                    {ev.credential_format === 'RAW_HEX'
                      ? `HEX:${ev.raw_hex}`
                      : `${ev.credential_format} FC:${ev.facility_code} CN:${ev.card_number}`}
                  </td>
                  <td>Every {ev.loop_interval}x</td>
                  <td style={{ display: 'flex', gap: 6 }}>
                    <button type="button" className="secondary" onClick={() => seekToMs(ev.trigger_pts_ms)} title="Seek">
                      <Play size={12} />
                    </button>
                    <button type="button" className="ok" onClick={() => onFireEventNow(ev.id)} title="Fire Now">
                      <Zap size={12} />
                    </button>
                    <button type="button" className="danger" onClick={() => onDeleteEvent(ev.id)} title="Delete">
                      <Trash2 size={12} />
                    </button>
                  </td>
                </tr>
              );
            })
          )}
        </tbody>
      </table>
    </div>
  );
}