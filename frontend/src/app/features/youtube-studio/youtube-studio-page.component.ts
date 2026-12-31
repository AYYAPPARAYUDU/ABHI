import { Component, OnDestroy, OnInit, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { HttpClient } from '@angular/common/http';
import { RouterLink } from '@angular/router';
import { getApiUrl } from '../../core/config/api-config';

@Component({
  selector: 'app-youtube-studio-page',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink],
  template: `
<div class="studio-wrap">
  <header class="studio-head">
    <div>
      <h1>📺 ABHI // YOUTUBE AI STUDIO & LIVE MONITOR</h1>
      <p>All Genres (Comedy · Story · Horror · Mythology · Motivation · Tech) · English / Telugu / Hindi · Zero Cloud Tokens</p>
    </div>
    <div class="head-actions">
      <a routerLink="/blast/gallery" class="btn-secondary">🎬 Open Video Gallery ({{ analytics()?.total_videos || 0 }})</a>
      <button class="btn-primary" (click)="generate()" [disabled]="isGenerating()">
        {{ isGenerating() ? '⏳ Generating...' : '🚀 Generate Video' }}
      </button>
    </div>
  </header>

  <!-- Generator Controls -->
  <section class="glass-panel controls-grid">
    <div class="field-group span-2">
      <label>Topic / Story Idea</label>
      <input [(ngModel)]="topic" placeholder="e.g., A funny train conductor replaces steel wheels with rubber tires..." />
    </div>
    <div class="field-group">
      <label>Genre</label>
      <select [(ngModel)]="genre" (change)="loadReferences()">
        <option value="comedy">😂 Comedy</option>
        <option value="story">📖 Life Story / Drama</option>
        <option value="horror">👻 Horror / Suspense</option>
        <option value="mythology">🕉️ Mythology</option>
        <option value="motivation">🔥 Motivation</option>
        <option value="finance">💰 Finance / Business</option>
        <option value="tech">🤖 Tech / AI</option>
      </select>
    </div>
    <div class="field-group">
      <label>Language</label>
      <select [(ngModel)]="lang">
        <option value="en">English</option>
        <option value="te">Telugu (తెలుగు)</option>
        <option value="hi">Hindi (हिन्दी)</option>
      </select>
    </div>
    <div class="field-group">
      <label>Visual Style</label>
      <select [(ngModel)]="style">
        <option value="threejs">🎥 Three.js Real Cinema (Depth + Shaders)</option>
        <option value="story">🎨 AI Story (SDXL-Turbo Scenes)</option>
        <option value="motion">✨ Motion UI (Gold Pill + Presenter)</option>
        <option value="blender">🧊 Blender 3D (Multi-Character)</option>
      </select>
    </div>
    <div class="field-group">
      <label>Local LLM</label>
      <select [(ngModel)]="model">
        <option value="qwen3:8b">qwen3:8b</option>
        <option value="abhi:latest">abhi:latest</option>
      </select>
    </div>
  </section>

  <!-- Live Monitor Room + Analytics -->
  <div class="two-col">
    <section class="glass-panel">
      <div class="panel-title">
        <span>🎥 LIVE MONITOR ROOM</span>
        <button class="btn-mini" (click)="refreshMonitor()">Refresh</button>
      </div>
      <div class="monitor-grid">
        <div class="preview-box">
          @if (previewUrl()) {
            <img [src]="previewUrl()" alt="Live Render Preview" />
          } @else {
            <span class="muted">Live scene preview appears here during render</span>
          }
        </div>
        <div class="telemetry-list font-monospace">
          <div class="t-row"><span>STATUS</span><strong class="accent">{{ monitor()?.status || 'idle' }}</strong></div>
          <div class="t-row"><span>STAGE</span><strong>{{ monitor()?.stage || 'Ready' }}</strong></div>
          <div class="t-row"><span>PROGRESS</span><strong>{{ monitor()?.current_frame || 0 }} / {{ monitor()?.total_frames || 0 }} ({{ monitor()?.render_pct || 0 }}%)</strong></div>
          <div class="t-row"><span>ETA</span><strong>{{ monitor()?.eta_sec || 0 }}s</strong></div>
          <div class="t-row"><span>GPU</span><strong>{{ gpu()?.name }} · {{ gpu()?.util_pct }}% · {{ gpu()?.temp_c }}°C</strong></div>
          <div class="t-row"><span>VRAM</span><strong>{{ gpu()?.vram_used_mb }} / {{ gpu()?.vram_total_mb }} MB</strong></div>
        </div>
      </div>
    </section>

    <section class="glass-panel">
      <div class="panel-title">
        <span>🌐 VIRAL REFERENCES ({{ genre | uppercase }})</span>
        <button class="btn-mini" (click)="loadReferences()">Scan Online</button>
      </div>
      <div class="refs-list">
        @for (r of references(); track r.url) {
          <div class="ref-item" (click)="useTopic(r.title)" title="Click to use as topic">
            <span class="ref-title">{{ r.title }}</span>
            <span class="ref-views">{{ r.views | number }} views</span>
          </div>
        } @empty {
          <p class="muted">Click "Scan Online" to pull viral {{ genre }} YouTube references.</p>
        }
      </div>
    </section>
  </div>
</div>
  `,
  styles: [`
    .studio-wrap { padding: 0; color: var(--text-primary, #f8fafc); display: flex; flex-direction: column; gap: 18px; }
    .studio-head { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px; }
    .studio-head h1 { margin: 0; font-size: 1.4rem; font-weight: 800; letter-spacing: 0.4px; }
    .studio-head p { margin: 4px 0 0; color: var(--text-muted, #94a3b8); font-size: 0.85rem; }
    .head-actions { display: flex; gap: 10px; }
    .btn-primary { background: linear-gradient(135deg, #ef4444, #f59e0b); border: none; color: #fff; padding: 10px 18px; border-radius: 10px; font-weight: 700; cursor: pointer; }
    .btn-secondary { background: rgba(255,255,255,0.06); border: 1px solid var(--border-subtle, rgba(255,255,255,0.16)); color: var(--text-primary, #f8fafc); padding: 10px 16px; border-radius: 10px; text-decoration: none; font-weight: 600; }
    .btn-mini { background: rgba(255,255,255,0.07); border: 1px solid var(--border-subtle, rgba(255,255,255,0.15)); color: var(--text-secondary, #cbd5e1); padding: 5px 11px; border-radius: 8px; cursor: pointer; font-size: 0.75rem; }
    .glass-panel { background: var(--surface-raised, rgba(16, 24, 38, 0.86)); border: 1px solid var(--border-subtle, rgba(255,255,255,0.1)); border-radius: 16px; padding: 20px; box-shadow: var(--abhi-raised-shadow, 0 8px 24px rgba(0,0,0,0.28)); }
    .controls-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 14px; }
    .span-2 { grid-column: span 2; }
    .field-group { display: flex; flex-direction: column; gap: 6px; }
    .field-group label { font-size: 0.74rem; color: var(--text-muted, #94a3b8); text-transform: uppercase; font-weight: 600; }
    .field-group input, .field-group select { background: var(--surface-inset, rgba(10, 15, 25, 0.85)); border: 1px solid var(--border-subtle, rgba(255,255,255,0.14)); color: var(--text-primary, #f8fafc); padding: 10px 12px; border-radius: 10px; }
    .two-col { display: grid; grid-template-columns: 1.15fr 1fr; gap: 18px; }
    .panel-title { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; font-weight: 700; font-size: 0.9rem; }
    .monitor-grid { display: grid; grid-template-columns: 180px 1fr; gap: 14px; }
    .preview-box { background: #020617; border: 1px solid rgba(255,255,255,0.1); border-radius: 10px; min-height: 220px; display: flex; align-items: center; justify-content: center; overflow: hidden; }
    .preview-box img { max-width: 100%; max-height: 250px; object-fit: contain; }
    .telemetry-list { display: flex; flex-direction: column; gap: 8px; }
    .t-row { display: flex; justify-content: space-between; padding: 7px 10px; background: rgba(255,255,255,0.03); border-radius: 6px; font-size: 0.78rem; }
    .accent { color: #22d3ee; }
    .refs-list { display: flex; flex-direction: column; gap: 8px; max-height: 260px; overflow-y: auto; }
    .ref-item { display: flex; justify-content: space-between; gap: 10px; padding: 9px 12px; background: rgba(255,255,255,0.04); border-radius: 8px; cursor: pointer; font-size: 0.82rem; }
    .ref-item:hover { background: rgba(56, 189, 248, 0.14); }
    .ref-title { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .ref-views { color: #38bdf8; font-weight: 700; flex-shrink: 0; }
    .muted { color: #64748b; font-size: 0.8rem; text-align: center; padding: 12px; }
    @media(max-width: 960px) { .two-col, .monitor-grid { grid-template-columns: 1fr; } .span-2 { grid-column: span 1; } }
  `]
})
export class YouTubeStudioPageComponent implements OnInit, OnDestroy {
  topic = '';
  genre = 'motivation';
  lang = 'en';
  style = 'threejs';
  model = 'qwen3:8b';

  monitor = signal<any>(null);
  gpu = signal<any>(null);
  previewUrl = signal<string>('');
  references = signal<any[]>([]);
  analytics = signal<any>(null);
  isGenerating = signal<boolean>(false);

  private timer: any;
  private pollTick = 0;

  constructor(private http: HttpClient) {}

  ngOnInit(): void {
    this.refreshMonitor();
    this.loadReferences();
    this.loadAnalytics();
    // Poll every 2.5s only while generating; slow to 15s when idle & skip if tab hidden
    this.timer = setInterval(() => {
      if (typeof document !== 'undefined' && document.hidden) return;
      this.pollTick++;
      if (this.isGenerating() || this.pollTick % 6 === 0) {
        this.refreshMonitor();
      }
    }, 2500);
  }

  ngOnDestroy(): void {
    if (this.timer) clearInterval(this.timer);
  }

  refreshMonitor(): void {
    this.http.get<any>(getApiUrl('/api/v1/youtube-studio/monitor')).subscribe({
      next: (res) => {
        this.monitor.set(res.monitor);
        this.gpu.set(res.gpu);
        this.isGenerating.set(!!res.is_running);
        if (res.has_preview) {
          this.previewUrl.set(getApiUrl(`/api/v1/youtube-studio/monitor/preview?t=${Date.now()}`));
        }
      },
      error: () => {}
    });
  }

  loadReferences(): void {
    this.http.get<any>(getApiUrl(`/api/v1/youtube-studio/references?genre=${this.genre}`)).subscribe({
      next: (res) => this.references.set(res.youtube_references || []),
      error: () => {}
    });
  }

  loadAnalytics(): void {
    this.http.get<any>(getApiUrl('/api/v1/youtube-studio/analytics')).subscribe({
      next: (res) => this.analytics.set(res),
      error: () => {}
    });
  }

  useTopic(t: string): void {
    this.topic = t;
  }

  generate(): void {
    if (!this.topic.trim()) return;
    this.isGenerating.set(true);
    this.http.post<any>(getApiUrl('/api/v1/youtube-studio/generate'), {
      topic: this.topic, style: this.style, lang: this.lang, genre: this.genre, model: this.model
    }).subscribe({
      next: () => this.refreshMonitor(),
      error: () => this.isGenerating.set(false)
    });
  }
}
