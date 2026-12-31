import { Component, OnInit, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { HttpClient } from '@angular/common/http';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { getApiUrl } from '../../core/config/api-config';

@Component({
  selector: 'app-youtube-hub-page',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink],
  template: `
<div class="hub-wrap">
  <header class="hub-head">
    <div>
      <h1>✍️ BLAST CREATOR HUB (CONTENT · CALENDAR · CLIPS · DRIVE · EARNINGS)</h1>
      <p>Every Blast YouTube tool unified in one advanced grid workspace</p>
    </div>
    <div class="tabs">
      <button [class.active]="tab() === 'seo'" (click)="tab.set('seo')">✍️ Content & SEO</button>
      <button [class.active]="tab() === 'calendar'" (click)="tab.set('calendar')">📅 Calendar</button>
      <button [class.active]="tab() === 'repurpose'" (click)="tab.set('repurpose')">✂️ Repurpose</button>
      <button [class.active]="tab() === 'drive'" (click)="tab.set('drive')">☁️ Drive Pipeline</button>
      <button [class.active]="tab() === 'channel'" (click)="tab.set('channel')">💰 Earnings & Settings</button>
    </div>
  </header>

  @if (tab() === 'seo') {
    <section class="glass-panel">
      <h3>🎯 AI SEO, Title & Hook Scorer (youtube-agent-skill)</h3>
      <div class="row-form">
        <input [(ngModel)]="seoTopic" placeholder="Enter video idea (any genre: comedy, horror, story, tech...)" />
        <select [(ngModel)]="seoLang">
          <option value="en">English</option>
          <option value="te">Telugu</option>
          <option value="hi">Hindi</option>
        </select>
        <button class="btn-primary" (click)="runSeo()" [disabled]="seoLoading()">
          {{ seoLoading() ? 'Scoring...' : '⚡ Generate & Score SEO' }}
        </button>
      </div>
      @if (seoResult()) {
        <div class="seo-out">
          <div class="scores">
            <span class="pill cyan">Title Score: {{ seoResult().title_score ?? '—' }}/100</span>
            <span class="pill amber">Hook Score: {{ seoResult().hook_score ?? '—' }}/100 ({{ seoResult().hook_formula || 'Formula' }})</span>
          </div>
          <p><strong>Title:</strong> {{ seoResult().title }}</p>
          <p><strong>Thumbnail Text:</strong> {{ seoResult().thumb_text }}</p>
          <p><strong>0–3s Hook:</strong> {{ seoResult().hook }}</p>
          <p><strong>Description:</strong> {{ seoResult().description }}</p>
          <p><strong>Tags:</strong> {{ (seoResult().tags || []).join(', ') }}</p>
        </div>
      }
    </section>
  }

  @if (tab() === 'calendar') {
    <section class="glass-panel">
      <h3>📅 Weekly 3x/Day Content Calendar (21 Videos / Week)</h3>
      <div class="cal-grid">
        @for (day of weekDays; track day) {
          <div class="cal-day">
            <div class="cal-day-head">{{ day }}</div>
            @for (s of slots(); track s.slot) {
              <div class="cal-slot">
                <span class="cal-time">{{ s.time_ist }}</span>
                <span class="cal-genre">{{ s.genre | titlecase }} ({{ s.lang | uppercase }})</span>
              </div>
            }
          </div>
        }
      </div>
    </section>
  }

  @if (tab() === 'repurpose') {
    <section class="glass-panel">
      <h3>✂️ Repurpose Video into Highlight Short (NVENC)</h3>
      <div class="row-form">
        <select [(ngModel)]="clipJobId">
          @for (v of videos(); track v.id) {
            <option [value]="v.id">{{ v.title }} ({{ v.duration_sec }}s)</option>
          }
        </select>
        <input type="number" [(ngModel)]="clipStart" placeholder="Start (sec)" style="width:120px" />
        <input type="number" [(ngModel)]="clipDur" placeholder="Length (sec)" style="width:120px" />
        <button class="btn-primary" (click)="cutClip()" [disabled]="clipLoading()">
          {{ clipLoading() ? 'Cutting...' : '✂️ Cut Highlight Short' }}
        </button>
      </div>
      @if (clipMsg()) {
        <p class="ok-msg">{{ clipMsg() }} — <a routerLink="/video-gallery" style="color:#38bdf8">Open Video Gallery</a></p>
      }
    </section>
  }

  @if (tab() === 'drive') {
    <section class="glass-panel">
      <h3>☁️ Google Drive → YouTube Auto-Pipeline</h3>
      <p style="color:#94a3b8; font-size:0.86rem;">Monitors your configured Drive / local vault folders and schedules automated 3x/day YouTube uploads.</p>
      <div class="two-col" style="margin-top:14px;">
        <div class="stat-box"><span>Vault Folder</span><strong>ABHI/media/videos/</strong></div>
        <div class="stat-box"><span>Daily Auto-Schedule</span><strong style="color:#10b981">09:00 · 17:30 · 21:00 IST</strong></div>
      </div>
    </section>
  }

  @if (tab() === 'channel') {
    <section class="glass-panel two-col">
      <div>
        <h3>📺 Channel & OAuth2 Settings</h3>
        <div class="stat-line"><span>Channel Handle</span><strong>&#64;BLAST.5</strong></div>
        <div class="stat-line"><span>YouTube OAuth2</span><strong [style.color]="analytics()?.oauth_connected ? '#10b981' : '#f43f5e'">{{ analytics()?.oauth_connected ? 'Connected' : 'Not Connected' }}</strong></div>
        <div class="stat-line"><span>Total Videos in Vault</span><strong>{{ analytics()?.total_videos || 0 }}</strong></div>
        <div class="stat-line"><span>Daily Target</span><strong>3 Videos / Day</strong></div>
      </div>
      <div>
        <h3>💰 Earnings & GPU Fund Tracker</h3>
        <div class="stat-line"><span>Target GPU Upgrade</span><strong style="color:#38bdf8">RTX 4090 / 5090 Box</strong></div>
        <div class="stat-line"><span>CTR Target</span><strong style="color:#fbbf24">&gt; 6.0% (Cycles + Gold Pill)</strong></div>
        <div class="stat-line"><span>Retention Target</span><strong style="color:#10b981">&gt; 50% (1–2 Word Captions)</strong></div>
        <div class="stat-line"><span>API Token Cost</span><strong style="color:#38bdf8">₹0.00 (100% Local)</strong></div>
      </div>
    </section>
  }
</div>
  `,
  styles: [`
    .hub-wrap { padding: 24px; color: #f8fafc; display: flex; flex-direction: column; gap: 18px; }
    .hub-head { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px; }
    .hub-head h1 { margin: 0; font-size: 1.3rem; }
    .hub-head p { margin: 4px 0 0; color: #94a3b8; font-size: 0.85rem; }
    .tabs { display: flex; gap: 8px; flex-wrap: wrap; }
    .tabs button { background: rgba(255,255,255,0.06); border: 1px solid rgba(255,255,255,0.14); color: #cbd5e1; padding: 8px 14px; border-radius: 8px; cursor: pointer; font-weight: 600; font-size: 0.82rem; }
    .tabs button.active { background: linear-gradient(135deg, #ef4444, #f59e0b); color: #fff; border-color: transparent; }
    .glass-panel { background: rgba(15, 23, 42, 0.82); border: 1px solid rgba(255,255,255,0.1); border-radius: 16px; padding: 20px; }
    .glass-panel h3 { margin: 0 0 14px; font-size: 1rem; }
    .row-form { display: flex; gap: 10px; flex-wrap: wrap; }
    .row-form input, .row-form select { background: #0f172a; border: 1px solid rgba(255,255,255,0.16); color: #f8fafc; padding: 10px 12px; border-radius: 8px; flex: 1; min-width: 150px; }
    .btn-primary { background: linear-gradient(135deg, #ef4444, #f59e0b); border: none; color: #fff; padding: 10px 18px; border-radius: 8px; font-weight: 700; cursor: pointer; }
    .seo-out { margin-top: 16px; padding: 14px; background: rgba(255,255,255,0.04); border-radius: 10px; display: flex; flex-direction: column; gap: 8px; font-size: 0.88rem; }
    .scores { display: flex; gap: 10px; margin-bottom: 6px; }
    .pill { padding: 4px 10px; border-radius: 12px; font-size: 0.78rem; font-weight: 700; }
    .pill.cyan { background: rgba(56,189,248,0.18); color: #38bdf8; }
    .pill.amber { background: rgba(245,158,11,0.18); color: #fbbf24; }
    .cal-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(145px, 1fr)); gap: 12px; }
    .cal-day { background: rgba(255,255,255,0.03); border: 1px solid rgba(255,255,255,0.08); border-radius: 12px; padding: 10px; display: flex; flex-direction: column; gap: 8px; }
    .cal-day-head { font-weight: 700; font-size: 0.85rem; color: #38bdf8; border-bottom: 1px solid rgba(255,255,255,0.08); padding-bottom: 6px; }
    .cal-slot { background: rgba(15,23,42,0.8); padding: 7px 8px; border-radius: 8px; font-size: 0.74rem; display: flex; flex-direction: column; gap: 2px; }
    .cal-time { color: #fbbf24; font-weight: 700; }
    .cal-genre { color: #cbd5e1; }
    .ok-msg { margin-top: 12px; color: #10b981; font-weight: 600; }
    .two-col { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }
    .stat-box { background: rgba(255,255,255,0.04); padding: 14px; border-radius: 10px; display: flex; justify-content: space-between; font-size: 0.86rem; }
    .stat-line { display: flex; justify-content: space-between; padding: 10px 0; border-bottom: 1px solid rgba(255,255,255,0.06); font-size: 0.86rem; }
    @media(max-width: 820px) { .two-col { grid-template-columns: 1fr; } }
  `]
})
export class YouTubeHubPageComponent implements OnInit {
  tab = signal<'seo' | 'calendar' | 'repurpose' | 'drive' | 'channel'>('seo');
  weekDays = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
  seoTopic = '';
  seoLang = 'en';
  seoLoading = signal(false);
  seoResult = signal<any>(null);

  videos = signal<any[]>([]);
  slots = signal<any[]>([]);
  clipJobId = '';
  clipStart = 0;
  clipDur = 25;
  clipLoading = signal(false);
  clipMsg = signal('');
  analytics = signal<any>(null);

  constructor(private http: HttpClient, private route: ActivatedRoute) {}

  ngOnInit(): void {
    this.route.queryParams.subscribe((p) => {
      if (p['tab'] && ['seo', 'calendar', 'repurpose', 'drive', 'channel'].includes(p['tab'])) {
        this.tab.set(p['tab']);
      }
    });
    this.http.get<any>(getApiUrl('/api/v1/youtube-studio/videos')).subscribe({
      next: (r) => {
        this.videos.set(r.videos || []);
        if (r.videos?.length) this.clipJobId = r.videos[0].id;
      }
    });
    this.http.get<any>(getApiUrl('/api/v1/youtube-studio/analytics')).subscribe({ next: (r) => this.analytics.set(r) });
    this.http.get<any>(getApiUrl('/api/v1/youtube-studio/schedule')).subscribe({ next: (r) => this.slots.set(r.slots || []) });
  }

  runSeo(): void {
    if (!this.seoTopic.trim()) return;
    this.seoLoading.set(true);
    this.http.post<any>(getApiUrl('/api/v1/youtube-studio/seo-pack'), { topic: this.seoTopic, lang: this.seoLang }).subscribe({
      next: (r) => { this.seoResult.set(r.seo); this.seoLoading.set(false); },
      error: () => this.seoLoading.set(false)
    });
  }

  cutClip(): void {
    if (!this.clipJobId) return;
    this.clipLoading.set(true);
    this.http.post<any>(getApiUrl('/api/v1/youtube-studio/repurpose'), {
      job_id: this.clipJobId, start_sec: this.clipStart, duration_sec: this.clipDur
    }).subscribe({
      next: (r) => { this.clipMsg.set(`Created clip: ${r.clip_id}`); this.clipLoading.set(false); },
      error: () => this.clipLoading.set(false)
    });
  }
}
