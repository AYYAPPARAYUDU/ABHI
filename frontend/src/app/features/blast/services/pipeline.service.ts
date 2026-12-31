import { Injectable, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { environment } from '../../../../environments/environment';

@Injectable({ providedIn: 'root' })
export class PipelineService {
  pipelineStatus = signal<any>({
    status: 'idle',
    lastRun: null,
    currentTopic: null,
    progress: 0,
    steps: []
  });
  monitorData = signal<any>({
    monitor: { stage: 'Idle', current_frame: 0, total_frames: 0, render_pct: 0, eta_sec: 0 },
    gpu: { name: 'RTX 5050', util_pct: 0, vram_used_mb: 0, vram_total_mb: 8151, temp_c: 0 },
    has_preview: false
  });
  previewUrl = signal<string>('');
  onlineRefs = signal<any>({ youtube_references: [], google_trends: [], instagram_hook_patterns: [] });
  loading = signal<boolean>(false);
  private pollInterval: any = null;

  private apiUrl = environment.apiUrl;

  constructor(private http: HttpClient) {
    this.loadRealStatus();
    this.loadMonitor();
  }

  loadMonitor(): void {
    this.http.get<any>(`${this.apiUrl}/pipeline/monitor`).subscribe({
      next: (res) => {
        if (res.success && res.data) {
          this.monitorData.set(res.data);
          if (res.data.has_preview) {
            this.previewUrl.set(`${this.apiUrl}/pipeline/monitor/preview?t=${Date.now()}`);
          }
        }
      },
      error: () => {}
    });
  }

  loadOnlineReferences(query: string = 'AI technology future'): void {
    this.http.get<any>(`${this.apiUrl}/pipeline/references?query=${encodeURIComponent(query)}`).subscribe({
      next: (res) => {
        if (res.success && res.data) this.onlineRefs.set(res.data);
      },
      error: () => {}
    });
  }

  loadRealStatus(): void {
    this.http.get<any>(`${this.apiUrl}/pipeline/status`).subscribe({
      next: (res) => {
        if (res.success && res.data) this.pipelineStatus.set(res.data);
      },
      error: () => {}
    });
  }

  runPipeline(topic?: string, autoUpload: boolean = false): void {
    this.loading.set(true);
    this.http.post<any>(`${this.apiUrl}/pipeline/run`, { topic, auto_upload: autoUpload }).subscribe({
      next: (res) => {
        if (res.success) {
          this.pipelineStatus.set(res.data);
          this.loading.set(false);
          this.startPolling();
        }
      },
      error: () => this.loading.set(false)
    });
  }

  run3DStudioPipeline(topic?: string, autoUpload: boolean = false, shorts: boolean = true, lang: string = 'en', style: string = 'motion'): void {
    this.loading.set(true);
    this.http.post<any>(`${this.apiUrl}/pipeline/run-3d`, { topic, auto_upload: autoUpload, shorts, lang, style }).subscribe({
      next: (res) => {
        if (res.success) {
          this.pipelineStatus.set(res.data);
          this.loading.set(false);
          this.startPolling();
        }
      },
      error: () => this.loading.set(false)
    });
  }

  resetPipeline(): void {
    this.http.post<any>(`${this.apiUrl}/pipeline/reset`, {}).subscribe({
      next: (res) => {
        if (res.success) this.loadRealStatus();
      }
    });
  }

  startPolling(): void {
    this.stopPolling();
    this.pollInterval = setInterval(() => {
      this.loadMonitor();
      this.http.get<any>(`${this.apiUrl}/pipeline/status`).subscribe({
        next: (res) => {
          if (res.success && res.data) {
            this.pipelineStatus.set(res.data);
            if (res.data.status === 'completed' || res.data.status === 'failed') {
              this.stopPolling();
            }
          }
        }
      });
    }, 2500);
  }

  stopPolling(): void {
    if (this.pollInterval) {
      clearInterval(this.pollInterval);
      this.pollInterval = null;
    }
  }
}
