import { Component, effect } from '@angular/core';
import { CommonModule } from '@angular/common';
import { AnalyticsService } from '../services/analytics.service';
import { ContentService } from '../services/content.service';
import { PipelineService } from '../services/pipeline.service';

@Component({
  selector: 'ag-dashboard',
  standalone: true,
  imports: [CommonModule],
  template: `
    <div class="dash">
      <!-- Header -->
      <div class="dash-header">
        <div>
          <h1 class="dash-title">⚡ BLAST Dashboard</h1>
          <p class="dash-sub">ABHI · Real-time channel overview · <span class="live-dot"></span> Live</p>
        </div>
        <button class="btn-run" (click)="runPipeline()" [disabled]="pipelineSvc.loading()">
          <i class="fas fa-bolt"></i>
          {{ pipelineSvc.loading() ? 'Running...' : 'Run Pipeline' }}
        </button>
      </div>

      <!-- KPI Cards -->
      <div class="row g-4 mb-4" *ngIf="!analyticsSvc.loading(); else loadingTpl">
        <div class="col-12 col-sm-6 col-lg-3">
          <div class="kpi-card kpi-cyan w-100">
            <div class="kpi-icon"><i class="fas fa-eye"></i></div>
            <div class="kpi-body">
              <span class="kpi-value">{{ (analyticsSvc.channelStats()?.totalViews || 0) | number }}</span>
              <span class="kpi-label">Total Views</span>
            </div>
            <div class="kpi-glow kpi-glow-cyan"></div>
          </div>
        </div>
        <div class="col-12 col-sm-6 col-lg-3">
          <div class="kpi-card kpi-purple w-100">
            <div class="kpi-icon"><i class="fas fa-users"></i></div>
            <div class="kpi-body">
              <span class="kpi-value">{{ (analyticsSvc.channelStats()?.totalSubs || 0) | number }}</span>
              <span class="kpi-label">Subscribers</span>
            </div>
            <div class="kpi-glow kpi-glow-purple"></div>
          </div>
        </div>
        <div class="col-12 col-sm-6 col-lg-3">
          <div class="kpi-card kpi-pink w-100">
            <div class="kpi-icon"><i class="fas fa-film"></i></div>
            <div class="kpi-body">
              <span class="kpi-value">{{ (analyticsSvc.channelStats()?.videoCount || 0) | number }}</span>
              <span class="kpi-label">Videos</span>
            </div>
            <div class="kpi-glow kpi-glow-pink"></div>
          </div>
        </div>
        <div class="col-12 col-sm-6 col-lg-3">
          <div class="kpi-card kpi-gold w-100">
            <div class="kpi-icon"><i class="fas fa-dollar-sign"></i></div>
            <div class="kpi-body">
              <span class="kpi-value">\${{ (analyticsSvc.channelStats()?.estimatedRevenue || 0) | number:'1.0-0' }}</span>
              <span class="kpi-label">Est. Revenue</span>
            </div>
            <div class="kpi-glow kpi-glow-gold"></div>
          </div>
        </div>
      </div>

      <ng-template #loadingTpl>
        <div class="loading-bar"><div class="loading-fill"></div></div>
        <p class="loading-text">Fetching real data from BLAST channel...</p>
      </ng-template>

      <!-- Error -->
      <div class="error-banner" *ngIf="analyticsSvc.error()">
        <i class="fas fa-exclamation-triangle"></i>
        {{ analyticsSvc.error() }} — <a href="http://localhost:8000/api/health" target="_blank">Check backend</a>
      </div>

      <!-- Revenue Strip -->
      <div class="row g-3 mb-4 rev-strip" *ngIf="analyticsSvc.channelStats() as s">
        <div class="col-6 col-md-4 col-xl-2 rev-item">
          <span class="rev-label"><i class="fas fa-bolt"></i> Today</span>
          <span class="rev-val cyan">\${{ (s.todayRevenue || 0) | number:'1.2-2' }}</span>
          <span class="rev-inr">₹{{ (s.todayRevenueINR || 0) | number:'1.0-0' }}</span>
        </div>
        <div class="d-none d-xl-block col-auto rev-divider"></div>
        <div class="col-6 col-md-4 col-xl-2 rev-item">
          <span class="rev-label"><i class="fas fa-calendar"></i> Month</span>
          <span class="rev-val purple">\${{ (s.monthlyRevenue || 0) | number:'1.2-2' }}</span>
          <span class="rev-inr">₹{{ (s.monthlyRevenueINR || 0) | number:'1.0-0' }}</span>
        </div>
        <div class="d-none d-xl-block col-auto rev-divider"></div>
        <div class="col-6 col-md-4 col-xl-2 rev-item">
          <span class="rev-label"><i class="fas fa-trophy"></i> Total</span>
          <span class="rev-val gold">\${{ (s.totalRevenue || 0) | number:'1.0-0' }}</span>
          <span class="rev-inr">₹{{ (s.totalRevenueINR || 0) | number:'1.0-0' }}</span>
        </div>
        <div class="d-none d-xl-block col-auto rev-divider"></div>
        <div class="col-6 col-md-6 col-xl-2 rev-item mt-3 mt-md-0">
          <span class="rev-label"><i class="fas fa-chart-bar"></i> CPM/RPM</span>
          <span class="rev-val lime">\${{ s.cpm || 4.5 }} / \${{ s.rpm || 3.2 }}</span>
          <span class="rev-inr">per 1000 views</span>
        </div>
        <div class="d-none d-xl-block col-auto rev-divider"></div>
        <div class="col-6 col-md-6 col-xl-2 rev-item mt-3 mt-md-0">
          <span class="rev-label"><i class="fas fa-clock"></i> Payout</span>
          <span class="rev-val pink">\${{ (s.estimatedPayout || 0) | number:'1.0-0' }}</span>
          <span class="rev-inr">{{ s.payoutDate || 'Jun 21' }}</span>
        </div>
      </div>

      <!-- Main Grid -->
      <div class="row g-4 main-grid">
        <!-- Pipeline Status -->
        <div class="col-12 col-lg-6">
          <div class="card card-pipeline h-100">
          <div class="card-head">
            <span class="card-title">⚙️ Pipeline Status</span>
            <span class="status-badge" [class]="'badge-' + (pipelineSvc.pipelineStatus().status || 'idle')">
              {{ pipelineSvc.pipelineStatus().status | titlecase }}
            </span>
          </div>
          <div class="progress-bar-wrap" *ngIf="pipelineSvc.pipelineStatus().progress > 0">
            <div class="progress-fill" [style.width.%]="pipelineSvc.pipelineStatus().progress"></div>
          </div>
          <div class="steps-list">
            <div class="step-row" *ngFor="let s of pipelineSvc.pipelineStatus().steps">
              <div class="step-icon" [class]="'step-' + s.status">
                <i class="fas" [ngClass]="{'fa-check': s.status==='completed','fa-spinner fa-spin': s.status==='running','fa-clock': s.status==='pending','fa-times': s.status==='failed'}"></i>
              </div>
              <div class="step-info">
                <span class="step-name">{{ s.name }}</span>
                <span class="step-msg">{{ s.message }}</span>
              </div>
            </div>
            <div class="step-empty" *ngIf="!pipelineSvc.pipelineStatus().steps?.length">
              <i class="fas fa-robot"></i> Click "Run Pipeline" to start Krishna AI
            </div>
          </div>
        </div>

        <!-- Views Chart -->
        <div class="col-12 col-lg-6">
          <div class="card card-chart h-100">
            <div class="card-head"><span class="card-title">📈 Views (30 days)</span></div>
            <svg viewBox="0 0 500 160" class="chart-svg" preserveAspectRatio="none" *ngIf="viewsLine">
              <defs>
                <linearGradient id="vg" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stop-color="#00e5c3" stop-opacity="0.4"/>
                  <stop offset="100%" stop-color="#00e5c3" stop-opacity="0"/>
                </linearGradient>
              </defs>
              <polyline [attr.points]="viewsFill" fill="url(#vg)" stroke="none"/>
              <polyline [attr.points]="viewsLine" fill="none" stroke="#00e5c3" stroke-width="2.5" stroke-linecap="round"/>
            </svg>
            <div class="chart-empty" *ngIf="!viewsLine"><i class="fas fa-chart-line"></i> Loading chart...</div>
          </div>
        </div>

        <!-- Recent Videos -->
        <div class="col-12">
          <div class="card card-videos">
            <div class="card-head">
              <span class="card-title">🎬 Recent Videos</span>
              <span class="card-count">{{ contentSvc.videos().length }} videos</span>
            </div>
            <div class="row g-3">
              <div class="col-12 col-md-6 col-xl-4" *ngFor="let v of contentSvc.videos().slice(0,6)">
                <div class="video-row h-100 m-0">
              <div class="vid-thumb" [style.backgroundImage]="v.thumbnail ? 'url(' + v.thumbnail + ')' : ''">
                <span *ngIf="!v.thumbnail"><i class="fas fa-play"></i></span>
              </div>
              <div class="vid-info">
                <span class="vid-title">{{ v.title }}</span>
                <div class="vid-meta">
                  <span><i class="fas fa-eye"></i> {{ v.views | number }}</span>
                  <span><i class="fas fa-heart"></i> {{ v.likes | number }}</span>
                  <span><i class="fas fa-comment"></i> {{ v.comments | number }}</span>
                </div>
              </div>
              </div>
              <div class="col-12 empty-state" *ngIf="!contentSvc.videos().length">
                <i class="fas fa-video"></i> Loading videos from BLAST channel...
              </div>
            </div>
          </div>
        </div>

        <!-- Trending Topics -->
        <div class="col-12">
          <div class="card card-topics">
            <div class="card-head"><span class="card-title">🔥 AI Trending Topics</span></div>
            <div class="row g-3">
              <div class="col-12 col-md-6 col-lg-4" *ngFor="let t of contentSvc.topics().slice(0,5); let i = index">
                <div class="topic-row h-100 m-0">
                  <div class="topic-rank" [class]="'rank-' + (i+1)">{{ t.score }}</div>
                  <div class="topic-info">
                    <span class="topic-title">{{ t.title }}</span>
                    <div class="topic-tags">
                      <span class="tag" *ngFor="let k of t.keywords?.slice(0,3)">{{ k }}</span>
                    </div>
                  </div>
                  <span class="topic-status" [class]="'ts-' + t.status">{{ t.status }}</span>
                </div>
              </div>
              <div class="col-12 empty-state" *ngIf="!contentSvc.topics().length">
                <i class="fas fa-fire"></i> Loading AI trending analysis...
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  `,
  styles: [`
    .dash { padding: 0; }
    .dash-header { display:flex; align-items:center; justify-content:space-between; margin-bottom:28px; }
    .dash-title { font-family:var(--ag-font-display); font-size:2.2rem; font-weight:900; background:linear-gradient(135deg,#00e5c3,#7c3aed,#ec4899); -webkit-background-clip:text; -webkit-text-fill-color:transparent; background-clip:text; }
    .dash-sub { color:var(--ag-text-muted); font-size:.85rem; margin-top:4px; display:flex; align-items:center; gap:6px; }
    .live-dot { width:8px; height:8px; border-radius:50%; background:#10b981; animation:ag-pulse-glow 2s infinite; display:inline-block; }
    .btn-run { background:linear-gradient(135deg,#00e5c3,#7c3aed); color:#050510; border:none; padding:12px 28px; border-radius:12px; font-weight:700; font-size:.95rem; cursor:pointer; display:flex; align-items:center; gap:8px; transition:all .2s; }
    .btn-run:hover { transform:translateY(-2px); box-shadow:0 0 30px rgba(0,229,195,0.4); }
    .btn-run:disabled { opacity:.6; cursor:not-allowed; }

    /* KPI Grid */
    .kpi-grid { display:grid; grid-template-columns:repeat(4,1fr); gap:20px; margin-bottom:24px; }
    .kpi-card { position:relative; overflow:hidden; padding:24px; border-radius:16px; border:1px solid rgba(255,255,255,0.08); backdrop-filter:blur(16px); transition:all .3s; cursor:default; }
    .kpi-card:hover { transform:translateY(-4px); }
    .kpi-icon { font-size:1.6rem; margin-bottom:12px; }
    .kpi-value { display:block; font-family:var(--ag-font-display); font-size:2rem; font-weight:900; line-height:1; }
    .kpi-label { display:block; font-size:.78rem; color:var(--ag-text-muted); margin-top:6px; text-transform:uppercase; letter-spacing:.5px; }
    .kpi-glow { position:absolute; bottom:-30px; right:-30px; width:100px; height:100px; border-radius:50%; filter:blur(40px); opacity:.4; }

    .kpi-cyan { background:linear-gradient(135deg,rgba(0,229,195,.12),rgba(0,229,195,.04)); border-color:rgba(0,229,195,.2); }
    .kpi-cyan .kpi-icon,.kpi-cyan .kpi-value { color:#00e5c3; }
    .kpi-glow-cyan { background:#00e5c3; }
    .kpi-purple { background:linear-gradient(135deg,rgba(124,58,237,.12),rgba(124,58,237,.04)); border-color:rgba(124,58,237,.2); }
    .kpi-purple .kpi-icon,.kpi-purple .kpi-value { color:#7c3aed; }
    .kpi-glow-purple { background:#7c3aed; }
    .kpi-pink { background:linear-gradient(135deg,rgba(236,72,153,.12),rgba(236,72,153,.04)); border-color:rgba(236,72,153,.2); }
    .kpi-pink .kpi-icon,.kpi-pink .kpi-value { color:#ec4899; }
    .kpi-glow-pink { background:#ec4899; }
    .kpi-gold { background:linear-gradient(135deg,rgba(251,191,36,.12),rgba(251,191,36,.04)); border-color:rgba(251,191,36,.2); }
    .kpi-gold .kpi-icon,.kpi-gold .kpi-value { color:#fbbf24; }
    .kpi-glow-gold { background:#fbbf24; }

    /* Loading */
    .loading-bar { height:4px; background:rgba(255,255,255,.06); border-radius:4px; margin-bottom:12px; overflow:hidden; }
    .loading-fill { height:100%; width:60%; background:linear-gradient(90deg,#00e5c3,#7c3aed,#ec4899); animation:ag-shimmer 1.5s infinite; background-size:200% 100%; }
    .loading-text { color:var(--ag-text-muted); font-size:.85rem; text-align:center; padding:16px 0; }

    /* Error */
    .error-banner { background:rgba(239,68,68,.1); border:1px solid rgba(239,68,68,.25); color:#ef4444; padding:12px 20px; border-radius:10px; margin-bottom:20px; font-size:.85rem; }
    .error-banner a { color:#f87171; text-decoration:underline; }

    /* Revenue Strip */
    .rev-strip { align-items:center; justify-content:space-between; padding:18px 28px; border-radius:14px; background:linear-gradient(135deg,rgba(0,229,195,.05),rgba(124,58,237,.04),rgba(236,72,153,.03)); border:1px solid rgba(0,229,195,.1); margin:0 0 24px 0; display: flex; flex-wrap: wrap; }
    .rev-item { display:flex; flex-direction:column; align-items:center; text-align:center; }
    .rev-label { font-size:.7rem; color:var(--ag-text-muted); text-transform:uppercase; letter-spacing:.4px; i { margin-right:4px; } }
    .rev-val { font-family:var(--ag-font-display); font-size:1.3rem; font-weight:800; margin:4px 0 2px; }
    .rev-inr { font-size:.7rem; color:var(--ag-text-muted); }
    .rev-divider { width:1px; height:44px; background:linear-gradient(180deg,transparent,rgba(255,255,255,.1),transparent); }
    .cyan { color:#00e5c3; } .purple { color:#7c3aed; } .gold { color:#fbbf24; } .lime { color:#84cc16; } .pink { color:#ec4899; }

    /* Main Grid */
    .card { background:rgba(15,15,35,.7); border:1px solid rgba(255,255,255,.07); border-radius:16px; padding:20px; backdrop-filter:blur(20px); transition:border-color .3s; }
    .card:hover { border-color:rgba(0,229,195,.2); }
    .card-videos { grid-column:1/-1; }
    .card-head { display:flex; align-items:center; justify-content:space-between; margin-bottom:16px; }
    .card-title { font-weight:700; font-size:1rem; color:var(--ag-text-primary); }
    .card-count { font-size:.75rem; color:var(--ag-text-muted); background:rgba(255,255,255,.05); padding:3px 10px; border-radius:20px; }

    /* Status Badge */
    .status-badge { font-size:.72rem; font-weight:700; padding:3px 12px; border-radius:20px; }
    .badge-idle { background:rgba(107,107,128,.15); color:#9ca3af; }
    .badge-running { background:rgba(59,130,246,.15); color:#3b82f6; }
    .badge-completed { background:rgba(16,185,129,.15); color:#10b981; }
    .badge-failed { background:rgba(239,68,68,.15); color:#ef4444; }

    /* Progress */
    .progress-bar-wrap { height:3px; background:rgba(255,255,255,.06); border-radius:3px; margin-bottom:14px; overflow:hidden; }
    .progress-fill { height:100%; background:linear-gradient(90deg,#00e5c3,#7c3aed,#ec4899); transition:width .5s ease; }

    /* Steps */
    .steps-list { display:flex; flex-direction:column; gap:8px; max-height:280px; overflow-y:auto; }
    .step-row { display:flex; align-items:center; gap:10px; padding:8px 0; border-bottom:1px solid rgba(255,255,255,.04); }
    .step-row:last-child { border-bottom:none; }
    .step-icon { width:26px; height:26px; border-radius:50%; display:flex; align-items:center; justify-content:center; font-size:.7rem; flex-shrink:0; }
    .step-completed { background:rgba(16,185,129,.15); color:#10b981; }
    .step-running { background:rgba(59,130,246,.15); color:#3b82f6; }
    .step-pending { background:rgba(107,107,128,.1); color:#6b7280; }
    .step-failed { background:rgba(239,68,68,.15); color:#ef4444; }
    .step-info { flex:1; }
    .step-name { display:block; font-size:.83rem; font-weight:500; }
    .step-msg { display:block; font-size:.72rem; color:var(--ag-text-muted); margin-top:1px; }
    .step-empty { color:var(--ag-text-muted); font-size:.85rem; text-align:center; padding:24px; }

    /* Chart */
    .chart-svg { width:100%; height:160px; }
    .chart-empty { text-align:center; color:var(--ag-text-muted); padding:40px; }

    /* Videos */
    .video-list { display:grid; grid-template-columns:repeat(auto-fill,minmax(300px,1fr)); gap:10px; }
    .video-row { display:flex; align-items:center; gap:12px; padding:10px; border-radius:10px; background:rgba(255,255,255,.02); border:1px solid rgba(255,255,255,.05); transition:all .2s; }
    .video-row:hover { background:rgba(255,255,255,.05); border-color:rgba(0,229,195,.2); }
    .vid-thumb { width:64px; height:42px; border-radius:6px; background:linear-gradient(135deg,rgba(0,229,195,.12),rgba(124,58,237,.08)); display:flex; align-items:center; justify-content:center; flex-shrink:0; background-size:cover; background-position:center; color:#00e5c3; font-size:.8rem; }
    .vid-info { flex:1; min-width:0; }
    .vid-title { display:block; font-size:.82rem; font-weight:500; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
    .vid-meta { display:flex; gap:10px; margin-top:4px; span { font-size:.7rem; color:var(--ag-text-muted); display:flex; align-items:center; gap:3px; } }
    .vid-link { color:var(--ag-text-muted); font-size:.8rem; padding:4px; transition:color .2s; } .vid-link:hover { color:#00e5c3; }

    /* Topics */
    .topics-list { display:flex; flex-direction:column; gap:8px; }
    .topic-row { display:flex; align-items:center; gap:12px; padding:10px; border-radius:10px; background:rgba(255,255,255,.02); border:1px solid rgba(255,255,255,.05); transition:all .2s; }
    .topic-row:hover { border-color:rgba(236,72,153,.2); }
    .topic-rank { width:38px; height:38px; border-radius:50%; display:flex; align-items:center; justify-content:center; font-weight:700; font-size:.82rem; flex-shrink:0; }
    .rank-1 { background:linear-gradient(135deg,rgba(251,191,36,.2),rgba(249,115,22,.1)); color:#fbbf24; border:1px solid rgba(251,191,36,.3); }
    .rank-2 { background:linear-gradient(135deg,rgba(0,229,195,.15),rgba(6,182,212,.1)); color:#00e5c3; border:1px solid rgba(0,229,195,.25); }
    .rank-3,.rank-4,.rank-5 { background:rgba(124,58,237,.12); color:#7c3aed; border:1px solid rgba(124,58,237,.2); }
    .topic-info { flex:1; min-width:0; }
    .topic-title { display:block; font-size:.82rem; font-weight:500; }
    .topic-tags { display:flex; gap:5px; margin-top:5px; flex-wrap:wrap; }
    .tag { font-size:.65rem; padding:2px 8px; border-radius:20px; background:rgba(0,229,195,.1); color:#00e5c3; border:1px solid rgba(0,229,195,.15); }
    .topic-status { font-size:.68rem; font-weight:700; padding:3px 10px; border-radius:20px; flex-shrink:0; }
    .ts-hot { background:rgba(239,68,68,.15); color:#ef4444; }
    .ts-trending { background:rgba(251,191,36,.15); color:#fbbf24; }
    .ts-new { background:rgba(16,185,129,.15); color:#10b981; }
    .empty-state { text-align:center; color:var(--ag-text-muted); padding:30px; font-size:.85rem; i { margin-right:6px; } }
  `]
})
export class DashboardComponent {
  viewsLine = '';
  viewsFill = '';

  constructor(
    public analyticsSvc: AnalyticsService,
    public contentSvc: ContentService,
    public pipelineSvc: PipelineService
  ) {
    effect(() => {
      const d = this.analyticsSvc.dailyViews();
      if (d.data.length > 1) {
        const max = Math.max(...d.data, 1);
        const pts = d.data.map((v, i) => {
          const x = (i / (d.data.length - 1)) * 500;
          const y = 150 - (v / max) * 140;
          return `${x},${y}`;
        });
        this.viewsLine = pts.join(' ');
        this.viewsFill = pts.join(' ') + ' 500,160 0,160';
      }
    });
  }

  runPipeline(): void {
    this.pipelineSvc.runPipeline();
  }
}
