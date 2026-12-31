import { Component, OnInit, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { HttpClient } from '@angular/common/http';
import { RouterLink } from '@angular/router';
import { getApiUrl } from '../../core/config/api-config';

@Component({
  selector: 'app-youtube-analytics-page',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink],
  template: `
<div class="an-wrap">
  <header class="an-head">
    <div>
      <h1>📈 YOUTUBE ANALYTICS & 3x DAILY SCHEDULER</h1>
      <p>Studio Production Telemetry · Genre & Language Breakdown · Peak Upload Windows</p>
    </div>
    <div class="an-actions">
      <a routerLink="/youtube-studio" class="btn-primary">🚀 Open YouTube Studio</a>
      <a routerLink="/video-gallery" class="btn-secondary">🎬 Video Gallery</a>
    </div>
  </header>

  <!-- Top KPI Cards -->
  <section class="kpi-grid">
    <div class="kpi-card">
      <span class="kpi-label">TOTAL VIDEOS GENERATED</span>
      <strong class="kpi-val cyan">{{ analytics()?.total_videos || 0 }}</strong>
      <span class="kpi-sub">Ready in ABHI Vault</span>
    </div>
    <div class="kpi-card">
      <span class="kpi-label">TOTAL MEDIA STORAGE</span>
      <strong class="kpi-val amber">{{ analytics()?.total_size_mb || 0 }} MB</strong>
      <span class="kpi-sub">1080×1920 NVENC MP4</span>
    </div>
    <div class="kpi-card">
      <span class="kpi-label">DAILY PUBLISH TARGET</span>
      <strong class="kpi-val emerald">3 / Day</strong>
      <span class="kpi-sub">09:00 · 17:30 · 21:00 IST</span>
    </div>
    <div class="kpi-card">
      <span class="kpi-label">YOUTUBE OAUTH2</span>
      <strong class="kpi-val" [class.emerald]="analytics()?.oauth_connected" [class.rose]="!analytics()?.oauth_connected">
        {{ analytics()?.oauth_connected ? 'CONNECTED' : 'LOCAL ONLY' }}
      </strong>
      <span class="kpi-sub">{{ analytics()?.oauth_connected ? 'Auto-Upload Ready' : 'Connect Google Token' }}</span>
    </div>
  </section>

  <!-- Charts Breakdown -->
  <div class="charts-grid">
    <section class="glass-panel">
      <h3>🎭 Production by Genre</h3>
      <div class="bars-list">
        @for (item of entries(analytics()?.by_genre); track item.key) {
          <div class="bar-row">
            <span class="bar-name">{{ item.key | uppercase }}</span>
            <div class="bar-track"><div class="bar-fill fill-cyan" [style.width.%]="pct(item.val)"></div></div>
            <span class="bar-num">{{ item.val }}</span>
          </div>
        } @empty { <p class="muted">No data yet</p> }
      </div>
    </section>

    <section class="glass-panel">
      <h3>🗣️ Production by Language</h3>
      <div class="bars-list">
        @for (item of entries(analytics()?.by_lang); track item.key) {
          <div class="bar-row">
            <span class="bar-name">{{ item.key | uppercase }}</span>
            <div class="bar-track"><div class="bar-fill fill-amber" [style.width.%]="pct(item.val)"></div></div>
            <span class="bar-num">{{ item.val }}</span>
          </div>
        } @empty { <p class="muted">No data yet</p> }
      </div>
    </section>

    <section class="glass-panel">
      <h3>🎨 Production by Visual Engine</h3>
      <div class="bars-list">
        @for (item of entries(analytics()?.by_style); track item.key) {
          <div class="bar-row">
            <span class="bar-name">{{ item.key | uppercase }}</span>
            <div class="bar-track"><div class="bar-fill fill-emerald" [style.width.%]="pct(item.val)"></div></div>
            <span class="bar-num">{{ item.val }}</span>
          </div>
        } @empty { <p class="muted">No data yet</p> }
      </div>
    </section>
  </div>

  <!-- Daily 3x Peak Publishing Schedule -->
  <section class="glass-panel">
    <div class="panel-top">
      <h3>📅 Daily 3-Video Peak Publishing Schedule (IST)</h3>
      <button class="btn-mini" (click)="saveSchedule()">💾 Save Schedule</button>
    </div>
    <div class="sched-grid">
      @for (slot of scheduleSlots(); track slot.slot) {
        <div class="sched-card">
          <div class="sched-head">
            <strong>{{ slot.label }}</strong>
            <label><input type="checkbox" [(ngModel)]="slot.enabled" /> Active</label>
          </div>
          <div class="sched-inputs">
            <input type="time" [(ngModel)]="slot.time_ist" />
            <select [(ngModel)]="slot.genre">
              <option value="comedy">Comedy</option>
              <option value="story">Life Story</option>
              <option value="horror">Horror</option>
              <option value="mythology">Mythology</option>
              <option value="motivation">Motivation</option>
              <option value="tech">Tech / AI</option>
            </select>
            <select [(ngModel)]="slot.lang">
              <option value="te">Telugu</option>
              <option value="hi">Hindi</option>
              <option value="en">English</option>
            </select>
          </div>
          <span class="sched-note">{{ slot.window_note }}</span>
        </div>
      }
    </div>
  </section>
</div>
  `,
  styles: [`
    .an-wrap { padding: 24px; color: #f8fafc; display: flex; flex-direction: column; gap: 18px; }
    .an-head { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px; }
    .an-head h1 { margin: 0; font-size: 1.35rem; }
    .an-head p { margin: 4px 0 0; color: #94a3b8; font-size: 0.85rem; }
    .an-actions { display: flex; gap: 10px; }
    .btn-primary { background: linear-gradient(135deg, #ef4444, #f59e0b); color: #fff; padding: 10px 16px; border-radius: 10px; text-decoration: none; font-weight: 700; }
    .btn-secondary { background: rgba(255,255,255,0.08); border: 1px solid rgba(255,255,255,0.18); color: #fff; padding: 10px 16px; border-radius: 10px; text-decoration: none; font-weight: 600; }
    .kpi-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 14px; }
    .kpi-card { background: rgba(15, 23, 42, 0.82); border: 1px solid rgba(255,255,255,0.1); border-radius: 14px; padding: 16px; display: flex; flex-direction: column; gap: 6px; }
    .kpi-label { font-size: 0.72rem; color: #94a3b8; letter-spacing: 0.5px; }
    .kpi-val { font-size: 1.65rem; }
    .kpi-sub { font-size: 0.75rem; color: #64748b; }
    .cyan { color: #38bdf8; } .amber { color: #fbbf24; } .emerald { color: #10b981; } .rose { color: #f43f5e; }
    .charts-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 16px; }
    .glass-panel { background: rgba(15, 23, 42, 0.78); border: 1px solid rgba(255,255,255,0.1); border-radius: 16px; padding: 18px; }
    .glass-panel h3 { margin: 0 0 14px; font-size: 0.95rem; }
    .bars-list { display: flex; flex-direction: column; gap: 10px; }
    .bar-row { display: grid; grid-template-columns: 95px 1fr 34px; align-items: center; gap: 10px; font-size: 0.78rem; }
    .bar-track { height: 10px; background: rgba(255,255,255,0.06); border-radius: 6px; overflow: hidden; }
    .bar-fill { height: 100%; border-radius: 6px; }
    .fill-cyan { background: #38bdf8; } .fill-amber { background: #fbbf24; } .fill-emerald { background: #10b981; }
    .panel-top { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; }
    .btn-mini { background: rgba(16,185,129,0.2); border: 1px solid rgba(16,185,129,0.4); color: #10b981; padding: 6px 12px; border-radius: 8px; cursor: pointer; font-weight: 700; }
    .sched-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 14px; }
    .sched-card { background: rgba(255,255,255,0.03); border: 1px solid rgba(255,255,255,0.08); border-radius: 12px; padding: 14px; display: flex; flex-direction: column; gap: 10px; }
    .sched-head { display: flex; justify-content: space-between; align-items: center; font-size: 0.85rem; }
    .sched-inputs { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 8px; }
    .sched-inputs input, .sched-inputs select { background: #0f172a; border: 1px solid rgba(255,255,255,0.16); color: #f8fafc; padding: 6px 8px; border-radius: 6px; font-size: 0.78rem; }
    .sched-note { font-size: 0.74rem; color: #94a3b8; }
    .muted { color: #64748b; font-size: 0.8rem; }
  `]
})
export class YouTubeAnalyticsPageComponent implements OnInit {
  analytics = signal<any>(null);
  scheduleSlots = signal<any[]>([
    { slot: 1, label: 'Slot 1 · Morning', time_ist: '09:00', genre: 'comedy', lang: 'te', enabled: true, window_note: 'Morning commute & early viewers' },
    { slot: 2, label: 'Slot 2 · Evening', time_ist: '17:30', genre: 'story', lang: 'te', enabled: true, window_note: 'Peak India after-work/college traffic' },
    { slot: 3, label: 'Slot 3 · Night Prime', time_ist: '21:00', genre: 'horror', lang: 'en', enabled: true, window_note: 'India night + Global daytime prime' },
  ]);

  constructor(private http: HttpClient) {}

  ngOnInit(): void {
    this.http.get<any>(getApiUrl('/api/v1/youtube-studio/analytics')).subscribe({
      next: (res) => this.analytics.set(res),
      error: () => {}
    });
    this.http.get<any>(getApiUrl('/api/v1/youtube-studio/schedule')).subscribe({
      next: (res) => { if (res.slots?.length) this.scheduleSlots.set(res.slots); },
      error: () => {}
    });
  }

  entries(obj: Record<string, number> | undefined): { key: string; val: number }[] {
    if (!obj) return [];
    return Object.entries(obj).map(([key, val]) => ({ key, val }));
  }

  pct(val: number): number {
    const total = Math.max(1, this.analytics()?.total_videos || 1);
    return Math.min(100, Math.round((val / total) * 100));
  }

  saveSchedule(): void {
    this.http.post<any>(getApiUrl('/api/v1/youtube-studio/schedule'), { slots: this.scheduleSlots() }).subscribe();
  }
}
