import { Component, effect, ChangeDetectorRef } from '@angular/core';
import { CommonModule } from '@angular/common';
import { AnalyticsService } from '../services/analytics.service';
import { ContentService } from '../services/content.service';

@Component({
  selector: 'ag-analytics',
  standalone: true,
  imports: [CommonModule],
  template: `
<div class="analytics-page">
  <div class="page-header">
    <div>
      <h1 class="page-ttl">📊 Analytics Lab</h1>
      <p class="page-sub">Real-time insights · BLAST (&#64;BLAST.5)</p>
    </div>
    <button class="btn-sync" (click)="refresh()"><i class="fas fa-sync-alt"></i> Sync Now</button>
  </div>

  <!-- Channel Stats Row -->
  <div class="stat-row" *ngIf="analyticsSvc.channelStats() as s">
    <div class="stat-box b-cyan"><span class="stat-n">{{ s.totalViews | number }}</span><span class="stat-l">Total Views</span></div>
    <div class="stat-box b-purple"><span class="stat-n">{{ s.totalSubs | number }}</span><span class="stat-l">Subscribers</span></div>
    <div class="stat-box b-pink"><span class="stat-n">{{ s.videoCount | number }}</span><span class="stat-l">Videos</span></div>
    <div class="stat-box b-gold"><span class="stat-n">\${{ s.estimatedRevenue | number:'1.0-0' }}</span><span class="stat-l">Est. Revenue</span></div>
    <div class="stat-box b-lime"><span class="stat-n">\${{ s.cpm || 4.5 }}</span><span class="stat-l">CPM</span></div>
    <div class="stat-box b-orange"><span class="stat-n">\${{ s.rpm || 3.2 }}</span><span class="stat-l">RPM</span></div>
  </div>

  <!-- Charts Grid -->
  <div class="charts-grid">
    <div class="chart-card c-cyan">
      <div class="chart-head"><span>👁️ Daily Views</span></div>
      <svg viewBox="0 0 500 160" preserveAspectRatio="none" class="chart-svg">
        <defs><linearGradient id="g1" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#00e5c3" stop-opacity=".35"/><stop offset="100%" stop-color="#00e5c3" stop-opacity="0"/></linearGradient></defs>
        <polyline [attr.points]="viewsFill" fill="url(#g1)" stroke="none"/>
        <polyline [attr.points]="viewsLine" fill="none" stroke="#00e5c3" stroke-width="2.5" stroke-linecap="round"/>
      </svg>
    </div>
    <div class="chart-card c-purple">
      <div class="chart-head"><span>⏱️ Watch Time (hrs)</span></div>
      <svg viewBox="0 0 500 160" preserveAspectRatio="none" class="chart-svg">
        <defs><linearGradient id="g2" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#7c3aed" stop-opacity=".35"/><stop offset="100%" stop-color="#7c3aed" stop-opacity="0"/></linearGradient></defs>
        <polyline [attr.points]="watchFill" fill="url(#g2)" stroke="none"/>
        <polyline [attr.points]="watchLine" fill="none" stroke="#7c3aed" stroke-width="2.5" stroke-linecap="round"/>
      </svg>
    </div>
    <div class="chart-card c-pink">
      <div class="chart-head"><span>👥 Subscriber Growth</span></div>
      <svg viewBox="0 0 500 160" preserveAspectRatio="none" class="chart-svg">
        <defs><linearGradient id="g3" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#ec4899" stop-opacity=".35"/><stop offset="100%" stop-color="#ec4899" stop-opacity="0"/></linearGradient></defs>
        <polyline [attr.points]="subsFill" fill="url(#g3)" stroke="none"/>
        <polyline [attr.points]="subsLine" fill="none" stroke="#ec4899" stroke-width="2.5" stroke-linecap="round"/>
      </svg>
    </div>
    <div class="chart-card c-gold">
      <div class="chart-head"><span>💰 Revenue (USD)</span></div>
      <svg viewBox="0 0 500 160" preserveAspectRatio="none" class="chart-svg">
        <defs><linearGradient id="g4" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#fbbf24" stop-opacity=".35"/><stop offset="100%" stop-color="#fbbf24" stop-opacity="0"/></linearGradient></defs>
        <polyline [attr.points]="revFill" fill="url(#g4)" stroke="none"/>
        <polyline [attr.points]="revLine" fill="none" stroke="#fbbf24" stroke-width="2.5" stroke-linecap="round"/>
      </svg>
    </div>
  </div>

  <!-- Videos Table -->
  <div class="table-card">
    <div class="table-head"><span>🎬 Top Videos</span><span class="count-badge">{{ analyticsSvc.loading() ? 'Loading...' : videos.length + ' videos' }}</span></div>
    <div class="table-wrap">
      <table>
        <thead><tr><th>Title</th><th>Views</th><th>Likes</th><th>Comments</th><th>Link</th></tr></thead>
        <tbody>
          <tr *ngFor="let v of videos">
            <td class="vid-cell">
              <div class="vid-t" [style.backgroundImage]="v.thumbnail ? 'url('+v.thumbnail+')' : ''">
                <i class="fas fa-play" *ngIf="!v.thumbnail"></i>
              </div>
              <span>{{ v.title }}</span>
            </td>
            <td class="c-cyan">{{ v.views | number }}</td>
            <td class="c-pink">{{ v.likes | number }}</td>
            <td class="c-purple">{{ v.comments | number }}</td>
            <td><a [href]="v.url" target="_blank" class="yt-link"><i class="fas fa-external-link-alt"></i></a></td>
          </tr>
          <tr *ngIf="!videos.length"><td colspan="5" class="empty">Loading real data from BLAST channel...</td></tr>
        </tbody>
      </table>
    </div>
  </div>
</div>
`,
  styles: [`
.analytics-page { padding:0; }
.page-header { display:flex; align-items:center; justify-content:space-between; margin-bottom:24px; }
.page-ttl { font-family:var(--ag-font-display); font-size:2rem; font-weight:900; background:linear-gradient(135deg,#00e5c3,#7c3aed,#ec4899); -webkit-background-clip:text; -webkit-text-fill-color:transparent; background-clip:text; }
.page-sub { color:var(--ag-text-muted); font-size:.85rem; margin-top:4px; }
.btn-sync { background:linear-gradient(135deg,#7c3aed,#6366f1); color:#fff; border:none; padding:10px 22px; border-radius:10px; font-weight:600; cursor:pointer; display:flex; align-items:center; gap:8px; transition:all .2s; }
.btn-sync:hover { transform:translateY(-2px); box-shadow:0 0 20px rgba(124,58,237,.4); }

.stat-row { display:grid; grid-template-columns:repeat(6,1fr); gap:14px; margin-bottom:24px; }
.stat-box { padding:18px; border-radius:12px; border:1px solid rgba(255,255,255,.08); backdrop-filter:blur(12px); transition:all .3s; }
.stat-box:hover { transform:translateY(-3px); }
.stat-n { display:block; font-family:var(--ag-font-display); font-size:1.5rem; font-weight:900; }
.stat-l { display:block; font-size:.7rem; color:var(--ag-text-muted); text-transform:uppercase; letter-spacing:.4px; margin-top:4px; }
.b-cyan { background:linear-gradient(135deg,rgba(0,229,195,.12),rgba(0,229,195,.04)); .stat-n { color:#00e5c3; } }
.b-purple { background:linear-gradient(135deg,rgba(124,58,237,.12),rgba(124,58,237,.04)); .stat-n { color:#7c3aed; } }
.b-pink { background:linear-gradient(135deg,rgba(236,72,153,.12),rgba(236,72,153,.04)); .stat-n { color:#ec4899; } }
.b-gold { background:linear-gradient(135deg,rgba(251,191,36,.12),rgba(251,191,36,.04)); .stat-n { color:#fbbf24; } }
.b-lime { background:linear-gradient(135deg,rgba(132,204,22,.12),rgba(132,204,22,.04)); .stat-n { color:#84cc16; } }
.b-orange { background:linear-gradient(135deg,rgba(249,115,22,.12),rgba(249,115,22,.04)); .stat-n { color:#f97316; } }

.charts-grid { display:grid; grid-template-columns:repeat(2,1fr); gap:18px; margin-bottom:24px; }
.chart-card { background:rgba(15,15,35,.7); border:1px solid rgba(255,255,255,.07); border-radius:14px; padding:18px; backdrop-filter:blur(16px); }
.chart-head { font-weight:700; margin-bottom:12px; font-size:.9rem; }
.chart-svg { width:100%; height:160px; }
.c-cyan { border-color:rgba(0,229,195,.15); .chart-head { color:#00e5c3; } }
.c-purple { border-color:rgba(124,58,237,.15); .chart-head { color:#7c3aed; } }
.c-pink { border-color:rgba(236,72,153,.15); .chart-head { color:#ec4899; } }
.c-gold { border-color:rgba(251,191,36,.15); .chart-head { color:#fbbf24; } }

.table-card { background:rgba(15,15,35,.7); border:1px solid rgba(255,255,255,.07); border-radius:14px; padding:20px; backdrop-filter:blur(16px); }
.table-head { display:flex; align-items:center; justify-content:space-between; margin-bottom:14px; font-weight:700; }
.count-badge { font-size:.72rem; background:rgba(255,255,255,.06); padding:3px 10px; border-radius:20px; color:var(--ag-text-muted); }
.table-wrap { overflow-x:auto; }
table { width:100%; border-collapse:collapse; }
th { text-align:left; padding:10px 14px; font-size:.75rem; text-transform:uppercase; letter-spacing:.4px; color:var(--ag-text-muted); border-bottom:1px solid rgba(255,255,255,.06); }
td { padding:12px 14px; font-size:.83rem; border-bottom:1px solid rgba(255,255,255,.04); }
tr:hover td { background:rgba(255,255,255,.02); }
.vid-cell { display:flex; align-items:center; gap:10px; max-width:320px; }
.vid-t { width:52px; height:34px; border-radius:5px; background:linear-gradient(135deg,rgba(0,229,195,.1),rgba(124,58,237,.08)); display:flex; align-items:center; justify-content:center; flex-shrink:0; background-size:cover; background-position:center; color:#00e5c3; font-size:.7rem; }
.c-cyan { color:#00e5c3; font-weight:600; }
.c-pink { color:#ec4899; font-weight:600; }
.c-purple { color:#7c3aed; font-weight:600; }
.yt-link { color:var(--ag-text-muted); transition:color .2s; } .yt-link:hover { color:#ec4899; }
.empty { text-align:center; color:var(--ag-text-muted); padding:30px; }

@media(max-width:1280px) { .stat-row { grid-template-columns:repeat(3,1fr); } .charts-grid { grid-template-columns:1fr; } }
@media(max-width:640px) { .stat-row { grid-template-columns:repeat(2,1fr); } }
  `]
})
export class AnalyticsComponent {
  viewsLine=''; viewsFill='';
  watchLine=''; watchFill='';
  subsLine=''; subsFill='';
  revLine=''; revFill='';
  videos: any[] = [];

  constructor(public analyticsSvc: AnalyticsService, private contentSvc: ContentService, private cdr: ChangeDetectorRef) {
    effect(() => {
      const v = this.analyticsSvc.dailyViews();
      const w = this.analyticsSvc.dailyWatchTime();
      const s = this.analyticsSvc.dailySubs();
      const r = this.analyticsSvc.dailyRevenue();
      if (v.data.length > 1) {
        this.viewsLine = this.buildLine(v.data); this.viewsFill = this.viewsLine + ' 500,160 0,160';
        this.watchLine = this.buildLine(w.data); this.watchFill = this.watchLine + ' 500,160 0,160';
        this.subsLine = this.buildLine(s.data); this.subsFill = this.subsLine + ' 500,160 0,160';
        this.revLine = this.buildLine(r.data); this.revFill = this.revLine + ' 500,160 0,160';
        this.cdr.markForCheck();
      }
    });
    effect(() => { this.videos = this.contentSvc.videos(); });
  }

  private buildLine(data: number[]): string {
    const max = Math.max(...data, 1);
    return data.map((v,i) => `${(i/(data.length-1))*500},${150-(v/max)*140}`).join(' ');
  }

  refresh() { this.analyticsSvc.loadAll(); }
}
