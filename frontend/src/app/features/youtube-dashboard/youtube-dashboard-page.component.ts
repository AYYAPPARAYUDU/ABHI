import { Component, OnInit, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { HttpClient } from '@angular/common/http';
import { RouterLink } from '@angular/router';
import { getApiUrl } from '../../core/config/api-config';

@Component({
  selector: 'app-youtube-dashboard-page',
  standalone: true,
  imports: [CommonModule, RouterLink],
  template: `
<div class="dash-wrap">
  <!-- Hero Command Banner -->
  <section class="hero-banner">
    <div>
      <span class="eyebrow">BLAST AI // &#64;BLAST.5 COMMAND CENTER</span>
      <h1>📺 YouTube Automation Dashboard</h1>
      <p>Zero-Token Local Studio · AI Story + Motion UI + Blender 3D · 3x Daily Peak Publishing</p>
    </div>
    <div class="hero-btns">
      <a routerLink="/youtube-studio" class="btn-glow">🚀 Create Video Now</a>
      <a routerLink="/video-gallery" class="btn-glass">🎬 Open Gallery</a>
    </div>
  </section>

  <!-- 4-Column Bento KPI Grid -->
  <section class="kpi-bento">
    <div class="bento-card cyan-border">
      <span class="k-lbl">GENERATED VIDEOS</span>
      <strong class="k-val cyan">{{ analytics()?.total_videos || 0 }}</strong>
      <span class="k-sub">Stored in ABHI Vault</span>
    </div>
    <div class="bento-card amber-border">
      <span class="k-lbl">VAULT STORAGE</span>
      <strong class="k-val amber">{{ analytics()?.total_size_mb || 0 }} MB</strong>
      <span class="k-sub">1080×1920 NVENC H.264</span>
    </div>
    <div class="bento-card emerald-border">
      <span class="k-lbl">DAILY TARGET</span>
      <strong class="k-val emerald">3 / Day</strong>
      <span class="k-sub">09:00 · 17:30 · 21:00 IST</span>
    </div>
    <div class="bento-card purple-border">
      <span class="k-lbl">TOKEN COST</span>
      <strong class="k-val purple">₹0.00</strong>
      <span class="k-sub">100% Local Ollama + SDXL</span>
    </div>
  </section>

  <!-- Blast Modules Bento Grid (All Pages Accessible in 1 Click) -->
  <section class="modules-section">
    <h2 class="sec-title">⚡ Blast Automation Suite</h2>
    <div class="modules-grid">
      <a routerLink="/youtube-studio" class="mod-card">
        <span class="mod-ico">🎥</span>
        <h4>AI Video Studio & Monitor</h4>
        <p>Generate AI Story, Motion UI, or Blender 3D Reels with live GPU & frame streaming.</p>
      </a>
      <a routerLink="/video-gallery" class="mod-card">
        <span class="mod-ico">🎬</span>
        <h4>Generated Videos Gallery</h4>
        <p>Watch, inspect scripts/metadata, and delete generated videos in one grid.</p>
      </a>
      <a routerLink="/youtube-analytics" class="mod-card">
        <span class="mod-ico">📈</span>
        <h4>Analytics & 3x Scheduler</h4>
        <p>Genre, language & visual engine charts plus daily 3-slot peak timing control.</p>
      </a>
      <a routerLink="/youtube-hub" [queryParams]="{tab: 'seo'}" class="mod-card">
        <span class="mod-ico">✍️</span>
        <h4>Content & SEO Studio</h4>
        <p>21 Hook Formulas + Title/Thumbnail CTR Linter powered by youtube-agent-skill.</p>
      </a>
      <a routerLink="/youtube-hub" [queryParams]="{tab: 'calendar'}" class="mod-card">
        <span class="mod-ico">📅</span>
        <h4>Content Calendar</h4>
        <p>Weekly 3-slot publishing planner across Comedy, Story, Horror & Tech.</p>
      </a>
      <a routerLink="/youtube-hub" [queryParams]="{tab: 'repurpose'}" class="mod-card">
        <span class="mod-ico">✂️</span>
        <h4>Shorts Repurposing</h4>
        <p>Clip any existing video into punchy highlight Shorts using NVENC.</p>
      </a>
      <a routerLink="/youtube-hub" [queryParams]="{tab: 'drive'}" class="mod-card">
        <span class="mod-ico">☁️</span>
        <h4>Drive Auto-Pipeline</h4>
        <p>Sync Drive video folders and queue automated YouTube uploads.</p>
      </a>
      <a routerLink="/youtube-hub" [queryParams]="{tab: 'channel'}" class="mod-card">
        <span class="mod-ico">💰</span>
        <h4>Earnings & Channel Settings</h4>
        <p>Track GPU fund revenue goals, RPM projections & OAuth2 connection.</p>
      </a>
    </div>
  </section>

  <!-- Bottom 2-Column Bento: Recent Videos + Daily Schedule -->
  <div class="bottom-grid">
    <section class="glass-box">
      <div class="box-head">
        <h3>🆕 Recent Generated Videos</h3>
        <a routerLink="/video-gallery" class="link-sm">View All →</a>
      </div>
      <div class="recent-list">
        @for (v of videos().slice(0, 4); track v.id) {
          <div class="recent-row">
            <span class="r-badge">{{ v.lang | uppercase }}</span>
            <span class="r-title">{{ v.title }}</span>
            <span class="r-meta">{{ v.genre }} · {{ v.size_mb }} MB</span>
          </div>
        } @empty { <p class="muted">No videos generated yet.</p> }
      </div>
    </section>

    <section class="glass-box">
      <div class="box-head">
        <h3>🕒 Today's 3x Peak Slots (IST)</h3>
        <a routerLink="/youtube-analytics" class="link-sm">Edit Schedule →</a>
      </div>
      <div class="recent-list">
        @for (s of slots(); track s.slot) {
          <div class="recent-row">
            <span class="r-badge time">{{ s.time_ist }}</span>
            <span class="r-title">{{ s.label }} ({{ s.genre | titlecase }})</span>
            <span class="r-meta" [style.color]="s.enabled ? '#10b981' : '#64748b'">{{ s.enabled ? '● ACTIVE' : 'PAUSED' }}</span>
          </div>
        }
      </div>
    </section>
  </div>
</div>
  `,
  styles: [`
    .dash-wrap { padding: 24px; color: #f8fafc; display: flex; flex-direction: column; gap: 22px; }
    .hero-banner { background: linear-gradient(135deg, rgba(15,23,42,0.92), rgba(30,41,59,0.85)); border: 1px solid rgba(56,189,248,0.28); border-radius: 18px; padding: 24px; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 16px; box-shadow: 0 12px 32px rgba(0,0,0,0.35); }
    .eyebrow { font-size: 0.72rem; letter-spacing: 1.2px; color: #38bdf8; font-weight: 700; }
    .hero-banner h1 { margin: 6px 0 4px; font-size: 1.6rem; }
    .hero-banner p { margin: 0; color: #94a3b8; font-size: 0.88rem; }
    .hero-btns { display: flex; gap: 12px; }
    .btn-glow { background: linear-gradient(135deg, #ef4444, #f59e0b); color: #fff; padding: 11px 20px; border-radius: 10px; text-decoration: none; font-weight: 700; box-shadow: 0 4px 18px rgba(239,68,68,0.35); }
    .btn-glass { background: rgba(255,255,255,0.08); border: 1px solid rgba(255,255,255,0.2); color: #f8fafc; padding: 11px 18px; border-radius: 10px; text-decoration: none; font-weight: 600; }
    .kpi-bento { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 16px; }
    .bento-card { background: rgba(15,23,42,0.82); border: 1px solid rgba(255,255,255,0.1); border-radius: 14px; padding: 18px; display: flex; flex-direction: column; gap: 6px; }
    .cyan-border { border-top: 3px solid #38bdf8; } .amber-border { border-top: 3px solid #fbbf24; }
    .emerald-border { border-top: 3px solid #10b981; } .purple-border { border-top: 3px solid #a855f7; }
    .k-lbl { font-size: 0.72rem; color: #94a3b8; letter-spacing: 0.6px; }
    .k-val { font-size: 1.75rem; }
    .k-sub { font-size: 0.76rem; color: #64748b; }
    .cyan { color: #38bdf8; } .amber { color: #fbbf24; } .emerald { color: #10b981; } .purple { color: #c084fc; }
    .sec-title { margin: 0 0 12px; font-size: 1.05rem; color: #e2e8f0; }
    .modules-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); gap: 14px; }
    .mod-card { background: rgba(15,23,42,0.75); border: 1px solid rgba(255,255,255,0.1); border-radius: 14px; padding: 16px; text-decoration: none; color: #f8fafc; transition: transform 0.18s, border-color 0.18s; display: flex; flex-direction: column; gap: 6px; }
    .mod-card:hover { transform: translateY(-3px); border-color: #38bdf8; background: rgba(30,41,59,0.88); }
    .mod-ico { font-size: 1.6rem; }
    .mod-card h4 { margin: 2px 0 0; font-size: 0.95rem; }
    .mod-card p { margin: 0; font-size: 0.78rem; color: #94a3b8; line-height: 1.4; }
    .bottom-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 18px; }
    .glass-box { background: rgba(15,23,42,0.8); border: 1px solid rgba(255,255,255,0.1); border-radius: 16px; padding: 18px; }
    .box-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; }
    .box-head h3 { margin: 0; font-size: 0.95rem; }
    .link-sm { color: #38bdf8; font-size: 0.8rem; text-decoration: none; font-weight: 600; }
    .recent-list { display: flex; flex-direction: column; gap: 8px; }
    .recent-row { display: flex; align-items: center; gap: 10px; padding: 9px 12px; background: rgba(255,255,255,0.03); border-radius: 8px; font-size: 0.82rem; }
    .r-badge { background: rgba(245,158,11,0.18); color: #fbbf24; padding: 2px 8px; border-radius: 6px; font-size: 0.7rem; font-weight: 700; }
    .r-badge.time { background: rgba(56,189,248,0.18); color: #38bdf8; }
    .r-title { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .r-meta { color: #94a3b8; font-size: 0.75rem; flex-shrink: 0; }
    .muted { color: #64748b; font-size: 0.8rem; }
    @media(max-width: 900px) { .bottom-grid { grid-template-columns: 1fr; } }
  `]
})
export class YouTubeDashboardPageComponent implements OnInit {
  analytics = signal<any>(null);
  videos = signal<any[]>([]);
  slots = signal<any[]>([]);

  constructor(private http: HttpClient) {}

  ngOnInit(): void {
    this.http.get<any>(getApiUrl('/api/v1/youtube-studio/analytics')).subscribe({ next: (r) => this.analytics.set(r), error: () => {} });
    this.http.get<any>(getApiUrl('/api/v1/youtube-studio/videos')).subscribe({ next: (r) => this.videos.set(r.videos || []), error: () => {} });
    this.http.get<any>(getApiUrl('/api/v1/youtube-studio/schedule')).subscribe({ next: (r) => this.slots.set(r.slots || []), error: () => {} });
  }
}
