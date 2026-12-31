import { Injectable, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { environment } from '../../../../environments/environment';

@Injectable({ providedIn: 'root' })
export class DrivePipelineService {
  // Signals for reactive state
  driveVideos = signal<any[]>([]);
  queue = signal<any[]>([]);
  history = signal<any[]>([]);
  pipelineHistory = signal<any[]>([]);
  stats = signal<any>({
    total_uploaded: 0,
    success_count: 0,
    failed_count: 0,
    success_rate: 0,
    total_drive_videos: 0,
    remaining_videos: 0,
    last_upload: null,
    quota: { used: 0, limit: 10000, remaining: 10000, uploads_remaining: 6 },
    schedule: {},
  });
  pipelineStatus = signal<any>({
    status: 'idle',
    progress: 0,
    steps: [],
    message: '',
  });
  authStatus = signal<any>({
    authenticated: false,
    drive_connected: false,
    youtube_connected: false,
    message: 'Checking...',
  });
  schedule = signal<any>({ config: {}, forecast: [] });
  loading = signal(false);

  private apiUrl = environment.apiUrl;
  private pollInterval: any = null;

  constructor(private http: HttpClient) {
    this.checkAuthStatus();
  }

  // ── Auth ──────────────────────────────────────────────────────────
  checkAuthStatus(): void {
    this.http.get<any>(`${this.apiUrl}/drive-pipeline/auth/status`).subscribe({
      next: (res) => {
        if (res.success) this.authStatus.set(res.data);
      },
      error: () => this.authStatus.set({ authenticated: false, message: 'Backend offline' }),
    });
  }

  connectGoogle(): void {
    this.http.post<any>(`${this.apiUrl}/drive-pipeline/auth/connect`, {}).subscribe({
      next: (res) => {
        if (res.success && res.auth_url) {
          window.open(res.auth_url, '_blank');
        }
      },
    });
  }

  // ── Drive Videos ──────────────────────────────────────────────────
  loadDriveVideos(): void {
    this.loading.set(true);
    this.http.get<any>(`${this.apiUrl}/drive-pipeline/videos`).subscribe({
      next: (res) => {
        if (res.success) this.driveVideos.set(res.data || []);
        this.loading.set(false);
      },
      error: () => this.loading.set(false),
    });
  }

  // ── Queue ─────────────────────────────────────────────────────────
  loadQueue(date?: string): void {
    const params = date ? `?target_date=${date}` : '';
    this.http.get<any>(`${this.apiUrl}/drive-pipeline/queue${params}`).subscribe({
      next: (res) => {
        if (res.success) this.queue.set(res.data || []);
      },
    });
  }

  generateQueue(): void {
    this.loading.set(true);
    this.http.post<any>(`${this.apiUrl}/drive-pipeline/queue/generate`, {}).subscribe({
      next: (res) => {
        if (res.success) this.queue.set(res.data || []);
        this.loading.set(false);
      },
      error: () => this.loading.set(false),
    });
  }

  updateQueueItem(id: string, data: any): void {
    this.http.put<any>(`${this.apiUrl}/drive-pipeline/queue/${id}`, data).subscribe({
      next: () => this.loadQueue(),
    });
  }

  removeQueueItem(id: string): void {
    this.http.delete<any>(`${this.apiUrl}/drive-pipeline/queue/${id}`).subscribe({
      next: () => this.loadQueue(),
    });
  }

  // ── Pipeline ──────────────────────────────────────────────────────
  runPipeline(): void {
    this.loading.set(true);
    this.http.post<any>(`${this.apiUrl}/drive-pipeline/run`, {}).subscribe({
      next: (res) => {
        if (res.success && res.data) this.pipelineStatus.set(res.data);
        this.loading.set(false);
        this.startPolling();
      },
      error: () => this.loading.set(false),
    });
  }

  loadPipelineStatus(): void {
    this.http.get<any>(`${this.apiUrl}/drive-pipeline/status`).subscribe({
      next: (res) => {
        if (res.success && res.data) this.pipelineStatus.set(res.data);
      },
    });
  }

  resetPipeline(): void {
    this.http.post<any>(`${this.apiUrl}/drive-pipeline/reset`, {}).subscribe({
      next: () => this.loadPipelineStatus(),
    });
  }

  uploadSingle(fileId: string, meta?: any): void {
    const body = { ...(meta || {}) };
    this.http.post<any>(`${this.apiUrl}/drive-pipeline/upload/${fileId}`, body).subscribe({
      next: () => {
        this.loadHistory();
        this.loadStats();
      },
    });
  }

  // ── History & Stats ───────────────────────────────────────────────
  loadHistory(): void {
    this.http.get<any>(`${this.apiUrl}/drive-pipeline/history`).subscribe({
      next: (res) => {
        if (res.success) this.history.set(res.data || []);
      },
    });
  }

  loadPipelineHistory(): void {
    this.http.get<any>(`${this.apiUrl}/drive-pipeline/pipeline-history`).subscribe({
      next: (res) => {
        if (res.success) this.pipelineHistory.set(res.data || []);
      },
    });
  }

  loadStats(): void {
    this.http.get<any>(`${this.apiUrl}/drive-pipeline/stats`).subscribe({
      next: (res) => {
        if (res.success) this.stats.set(res.data);
      },
    });
  }

  // ── Schedule ──────────────────────────────────────────────────────
  loadSchedule(): void {
    this.http.get<any>(`${this.apiUrl}/drive-pipeline/schedule`).subscribe({
      next: (res) => {
        if (res.success) this.schedule.set(res.data);
      },
    });
  }

  // ── Polling ───────────────────────────────────────────────────────
  startPolling(): void {
    this.stopPolling();
    this.pollInterval = setInterval(() => {
      this.http.get<any>(`${this.apiUrl}/drive-pipeline/status`).subscribe({
        next: (res) => {
          if (res.success && res.data) {
            this.pipelineStatus.set(res.data);
            if (res.data.status === 'completed' || res.data.status === 'failed') {
              this.stopPolling();
              this.loadHistory();
              this.loadStats();
              this.loadQueue();
            }
          }
        },
      });
    }, 3000);
  }

  stopPolling(): void {
    if (this.pollInterval) {
      clearInterval(this.pollInterval);
      this.pollInterval = null;
    }
  }
}
