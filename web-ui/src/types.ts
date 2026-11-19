export type CredentialFormat =
  | 'WIEGAND_26'
  | 'WIEGAND_34'
  | 'WIEGAND_35_CORP1000'
  | 'WIEGAND_37_H10302'
  | 'WIEGAND_37_H10304'
  | 'RAW_HEX';

export interface WorkerSnapshot {
  stream_slug: string;
  state: 'stopped' | 'starting' | 'running' | 'backoff' | 'failed';
  pid: number | null;
  duration_ms: number;
  current_pts_ms: number;
  loop_count: number;
  restart_count: number;
  uptime_seconds: number;
  last_error: string | null;
}

export interface StreamItem {
  id: string;
  slug: string;
  name: string;
  video_path: string;
  duration_ms: number;
  target_fps: number;
  gop_seconds: number;
  enabled: boolean;
  rtsp_url: string;
  worker: WorkerSnapshot | null;
  transcoding_pct?: number | null;
}

export interface PanelTarget {
  id: string;
  name: string;
  panel_model: 'MERCURY_MP1501' | 'AVIGILON_OP_CR_SDC';
  reader_port: number;
  protocol: 'WIEGAND' | 'OSDP';
  hardware_channel: number;
  osdp_address: number;
  pulse_width_us: number;
  pulse_interval_us: number;
}

export interface ScheduledEvent {
  id: string;
  stream_id: string;
  panel_target_id: string;
  label: string;
  trigger_pts_ms: number;
  latency_offset_ms: number;
  credential_format: CredentialFormat;
  facility_code: number;
  card_number: number;
  raw_hex: string | null;
  loop_interval: number;
  enabled: boolean;
}

export interface AuditRecord {
  id: number | null;
  event_id: string | null;
  stream_slug: string;
  panel_target_name: string;
  protocol: 'WIEGAND' | 'OSDP';
  credential_summary: string;
  pts_ms: number;
  loop_index: number;
  status: 'SENT' | 'DRY_RUN' | 'ERROR';
  detail: string;
  fired_at: string;
}

export interface BridgeTelemetry {
  connected: boolean;
  dry_run: boolean;
  port: string | null;
  usb_serial_number: string | null;
  firmware_version: string | null;
  tx_count: number;
  error_count: number;
  last_error: string | null;
}

export interface WatchdogStatus {
  mediamtx_reachable: boolean;
  active_paths: number;
  stall_recoveries: number;
  last_check_error: string | null;
}
export interface PicoFlashTelemetry {
  state: string;
  bootsel_drive: string | null;
  auto_flash_enabled: boolean;
  firmware_available: boolean;
  last_message: string | null;
  last_flashed_at: string | null;
}