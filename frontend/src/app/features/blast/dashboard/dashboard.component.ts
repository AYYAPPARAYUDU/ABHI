import { Component, effect } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterModule } from '@angular/router';
import { AnalyticsService } from '../services/analytics.service';
import { ContentService } from '../services/content.service';
import { PipelineService } from '../services/pipeline.service';

@Component({
  selector: 'ag-dashboard',
  standalone: true,
  imports: [CommonModule, RouterModule],
  template: `
    <div class="dash">
      <!-- Top Action Bar -->
      <div class="dash-header">
        <div>
          <h1 class="dash-title">Channel Command Overview</h1>
          <p class="dash-sub">
            <span class="live-dot"></span>
            Real-time YouTube metrics, monetization telemetry &amp; AI pipeline status
          </p>
        </div>
        <div class="dash-actions">
          <a routerLink="/blast/studio" class="btn-outline">
            <i class="fas fa-wand-magic-sparkles"></i> Open AI Studio
          </a>
          <button class="btn-run" (click)="runPipeline()" [disabled]="pipelineSvc.loading()">
            <i class="fas fa-bolt"></i>
            {{ pipelineSvc.loading() ? 'Running...' : 'Run Pipeline' }}
          </button>
        </div>
      </div>

      <!-- KPI Cards -->
      <div class="kpi-grid" *ngIf="!analyticsSvc.loading(); else loadingTpl">
        <div class="kpi-card kpi-cyan">
          <div class="kpi-top">
            <span class="kpi-label">Total Views</span>
            <div class="kpi-icon"><i class="fas fa-eye"></i></div>
          </div>
          <span class="kpi-value">{{ (analyticsSvc.channelStats()?.totalViews || 0) | number }}</span>
          <span class="kpi-foot">All-time channel reach</span>
        </div>

        <div class="kpi-card kpi-purple">
          <div class="kpi-top">
            <span class="kpi-label">Subscribers</span>
            <div class="kpi-icon"><i class="fas fa-users"></i></div>
          </div>
          <span class="kpi-value">{{ (analyticsSvc.channelStats()?.totalSubs || 0) | number }}</span>
          <span class="kpi-foot">Active community base</span>
        </div>

        <div class="kpi-card kpi-pink">
          <div class="kpi-top">
            <span class="kpi-label">Published Videos</span>
            <div class="kpi-icon"><i class="fas fa-film"></i></div>
          </div>
          <span class="kpi-value">{{ (analyticsSvc.channelStats()?.videoCount || 0) | number }}</span>
          <span class="kpi-foot">&#64;BLAST.5 catalog</span>
        </div>

        <div class="kpi-card kpi-gold">
          <div class="kpi-top">
            <span class="kpi-label">Est. Revenue</span>
            <div class="kpi-icon"><i class="fas fa-dollar-sign"></i></div>
          </div>
          <span class="kpi-value">\${{ (analyticsSvc.channelStats()?.estimatedRevenue || 0) | number:'1.2-2' }}</span>
          <span class="kpi-foot">₹{{ (analyticsSvc.channelStats()?.totalRevenueINR || 0) | number:'1.0-0' }} INR est.</span>
        </div>
      </div>

      <ng-template #loadingTpl>
        <div class="loading-bar"><div class="loading-fill"></div></div>
        <p class="loading-text">Fetching real data from &#64;BLAST.5 channel...</p>
      </ng-template>

      <!-- Error -->
      <div class="error-banner" *ngIf="analyticsSvc.error()">
        <i class="fas fa-exclamation-triangle"></i>
        {{ analyticsSvc.error() }} — <a href="http://127.0.0.1:8000/api/health" target="_blank">Check backend</a>
      </div>

      <!-- Revenue Telemetry Strip -->
      <div class="rev-strip" *ngIf="analyticsSvc.channelStats() as s">
        <div class="rev-item">
          <span class="rev-label"><i class="fas fa-bolt"></i> Today</span>
          <span class="rev-val cyan">\${{ (s.todayRevenue || 0) | number:'1.2-2' }}</span>
          <span class="rev-inr">₹{{ (s.todayRevenueINR || 0) | number:'1.0-0' }}</span>
        </div>
        <div class="rev-item">
          <span class="rev-label"><i class="fas fa-calendar"></i> Month</span>
          <span class="rev-val purple">\${{ (s.monthlyRevenue || 0) | number:'1.2-2' }}</span>
          <span class="rev-inr">₹{{ (s.monthlyRevenueINR || 0) | number:'1.0-0' }}</span>
        </div>
        <div class="rev-item">
          <span class="rev-label"><i class="fas fa-trophy"></i> Total</span>
          <span class="rev-val gold">\${{ (s.totalRevenue || 0) | number:'1.2-2' }}</span>
          <span class="rev-inr">₹{{ (s.totalRevenueINR || 0) | number:'1.0-0' }}</span>
        </div>
        <div class="rev-item">
          <span class="rev-label"><i class="fas fa-chart-bar"></i> CPM / RPM</span>
          <span class="rev-val lime">\${{ s.cpm || 4.5 }} / \${{ s.rpm || 3.2 }}</span>
          <span class="rev-inr">per 1,000 views</span>
        </div>
        <div class="rev-item">
          <span class="rev-label"><i class="fas fa-clock"></i> Next Payout</span>
          <span class="rev-val pink">\${{ (s.estimatedPayout || 0) | number:'1.0-0' }}</span>
          <span class="rev-inr">{{ s.payoutDate || 'Monthly 21st' }}</span>
        </div>
      </div>

      <!-- Two-Column Operations Grid -->
      <div class="ops-grid">
        <!-- Pipeline Status -->
        <div class="panel-card">
          <div class="card-head">
            <span class="card-title"><i class="fas fa-gears text-info"></i> Pipeline Status</span>
            <span class="status-badge" [class]="'badge-' + (pipelineSvc.pipelineStatus().status || 'idle')">
              {{ (pipelineSvc.pipelineStatus().status || 'idle') | titlecase }}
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
              <i class="fas fa-robot"></i>
              <span>Pipeline ready. Click <strong>Run Pipeline</strong> to generate &amp; process the next video.</span>
            </div>
          </div>
        </div>

        <!-- Views Chart -->
        <div class="panel-card">
          <div class="card-head">
            <span class="card-title"><i class="fas fa-chart-area text-success"></i> Views Trend (30 Days)</span>
            <a routerLink="/blast/analytics" class="card-link">Full Lab →</a>
          </div>
          <svg viewBox="0 0 500 160" class="chart-svg" preserveAspectRatio="none" *ngIf="viewsLine">
            <defs>
              <linearGradient id="vg" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stop-color="#00e5c3" stop-opacity="0.38"/>
                <stop offset="100%" stop-color="#00e5c3" stop-opacity="0"/>
              </linearGradient>
            </defs>
            <polyline [attr.points]="viewsFill" fill="url(#vg)" stroke="none"/>
            <polyline [attr.points]="viewsLine" fill="none" stroke="#00e5c3" stroke-width="2.5" stroke-linecap="round"/>
          </svg>
          <div class="chart-empty" *ngIf="!viewsLine">
            <i class="fas fa-chart-line"></i> Loading daily chart telemetry...
          </div>
        </div>
      </div>

      <!-- Recent Videos Structured Table -->
      <div class="panel-card">
        <div class="card-head">
          <span class="card-title"><i class="fas fa-film text-warning"></i> Recent Channel Videos</span>
          <div class="head-right">
            <span class="card-count">{{ contentSvc.videos().length }} videos</span>
            <a routerLink="/blast/content-studio" class="card-link">Content Studio →</a>
          </div>
        </div>

        <div class="table-wrap" *ngIf="contentSvc.videos().length; else emptyVideosTpl">
          <table class="data-table">
            <thead>
              <tr>
                <th>Video</th>
                <th>Published</th>
                <th class="num">Views</th>
                <th class="num">Likes</th>
                <th class="num">Comments</th>
                <th>Status</th>
                <th class="num">Watch</th>
              </tr>
            </thead>
            <tbody>
              <tr *ngFor="let v of contentSvc.videos().slice(0, 8)">
                <td>
                  <div class="vid-cell">
                    <div class="vid-thumb" [style.backgroundImage]="v.thumbnail ? 'url(' + v.thumbnail + ')' : ''">
                      <i class="fas fa-play" *ngIf="!v.thumbnail"></i>
                    </div>
                    <span class="vid-title" [title]="v.title">{{ v.title }}</span>
                  </div>
                </td>
                <td class="muted">{{ v.publishedAt ? (v.publishedAt | date:'mediumDate') : '—' }}</td>
                <td class="num cyan">{{ (v.views || 0) | number }}</td>
                <td class="num pink">{{ (v.likes || 0) | number }}</td>
                <td class="num purple">{{ (v.comments || 0) | number }}</td>
                <td><span class="topic-status ts-new">{{ v.status || 'published' }}</span></td>
                <td class="num">
                  <a *ngIf="v.url" [href]="v.url" target="_blank" class="vid-link" title="Open on YouTube">
                    <i class="fas fa-external-link-alt"></i>
                  </a>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <ng-template #emptyVideosTpl>
          <div class="empty-state">
            <i class="fas fa-video"></i> Loading videos from &#64;BLAST.5 channel...
          </div>
        </ng-template>
      </div>

      <!-- AI Trending Topics -->
      <div class="panel-card">
        <div class="card-head">
          <span class="card-title"><i class="fas fa-fire text-danger"></i> AI Trending Topics &amp; Hooks</span>
          <a routerLink="/blast/content-studio" class="card-link">Generate Script →</a>
        </div>
        <div class="topics-grid" *ngIf="contentSvc.topics().length; else emptyTopicsTpl">
          <div class="topic-row" *ngFor="let t of contentSvc.topics().slice(0, 6); let i = index">
            <div class="topic-rank" [class]="'rank-' + (i + 1)">{{ t.score }}</div>
            <div class="topic-info">
              <span class="topic-title">{{ t.title }}</span>
              <div class="topic-tags">
                <span class="tag" *ngFor="let k of t.keywords?.slice(0, 3)">{{ k }}</span>
              </div>
            </div>
            <span class="topic-status" [class]="'ts-' + t.status">{{ t.status }}</span>
          </div>
        </div>
        <ng-template #emptyTopicsTpl>
          <div class="empty-state">
            <i class="fas fa-fire"></i> Loading AI trending analysis...
          </div>
        </ng-template>
      </div>
    </div>
  `,
  styles: [`
    .dash { display: flex; flex-direction: column; gap: 20px; }

    .dash-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 14px;
    }

    .dash-title {
      margin: 0;
      font-family: var(--ag-font-display);
      font-size: 1.55rem;
      font-weight: 800;
      color: var(--text-primary, #f8fafc);
    }

    .dash-sub {
      color: var(--ag-text-muted);
      font-size: 0.84rem;
      margin: 4px 0 0;
      display: flex;
      align-items: center;
      gap: 8px;
    }

    .live-dot {
      width: 8px;
      height: 8px;
      border-radius: 50%;
      background: #10b981;
      box-shadow: 0 0 8px #10b981;
      display: inline-block;
    }

    .dash-actions { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }

    .btn-outline {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      padding: 10px 18px;
      border-radius: 12px;
      font-size: 0.86rem;
      font-weight: 600;
      text-decoration: none;
      color: var(--text-primary, #f8fafc);
      background: rgba(255, 255, 255, 0.05);
      border: 1px solid var(--border-subtle, rgba(255, 255, 255, 0.14));
      transition: all 0.2s;
    }

    .btn-outline:hover { border-color: #00e5c3; color: #00e5c3; }

    .btn-run {
      background: linear-gradient(135deg, #00e5c3, #3b82f6);
      color: #061014;
      border: none;
      padding: 10px 22px;
      border-radius: 12px;
      font-weight: 700;
      font-size: 0.88rem;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 8px;
      transition: all 0.2s;
    }

    .btn-run:hover:not(:disabled) { transform: translateY(-1px); box-shadow: 0 6px 24px rgba(0, 229, 195, 0.3); }
    .btn-run:disabled { opacity: 0.6; cursor: not-allowed; }

    /* KPI Bento Grid */
    .kpi-grid {
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 16px;
    }

    .kpi-card {
      padding: 18px 20px;
      border-radius: 16px;
      background: var(--surface-raised, rgba(16, 24, 38, 0.86));
      border: 1px solid var(--border-subtle, rgba(255, 255, 255, 0.09));
      box-shadow: var(--abhi-raised-shadow, 0 8px 24px rgba(0, 0, 0, 0.28));
      display: flex;
      flex-direction: column;
      gap: 8px;
      transition: transform 0.2s, border-color 0.2s;
    }

    .kpi-card:hover { transform: translateY(-2px); border-color: rgba(255, 255, 255, 0.2); }

    .kpi-top { display: flex; align-items: center; justify-content: space-between; }

    .kpi-label {
      font-size: 0.74rem;
      color: var(--ag-text-muted);
      text-transform: uppercase;
      letter-spacing: 0.6px;
      font-weight: 700;
    }

    .kpi-icon {
      width: 34px;
      height: 34px;
      border-radius: 10px;
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 0.95rem;
    }

    .kpi-value {
      font-family: var(--ag-font-display);
      font-size: 1.9rem;
      font-weight: 800;
      line-height: 1.1;
      font-variant-numeric: tabular-nums;
    }

    .kpi-foot { font-size: 0.74rem; color: var(--ag-text-muted); }

    .kpi-cyan .kpi-icon { background: rgba(0, 229, 195, 0.14); color: #00e5c3; }
    .kpi-cyan .kpi-value { color: #00e5c3; }
    .kpi-purple .kpi-icon { background: rgba(124, 58, 237, 0.16); color: #a78bfa; }
    .kpi-purple .kpi-value { color: #a78bfa; }
    .kpi-pink .kpi-icon { background: rgba(236, 72, 153, 0.16); color: #f472b6; }
    .kpi-pink .kpi-value { color: #f472b6; }
    .kpi-gold .kpi-icon { background: rgba(251, 191, 36, 0.16); color: #fbbf24; }
    .kpi-gold .kpi-value { color: #fbbf24; }

    /* Revenue Telemetry Strip */
    .rev-strip {
      display: grid;
      grid-template-columns: repeat(5, minmax(0, 1fr));
      gap: 12px;
      padding: 16px 20px;
      border-radius: 16px;
      background: var(--surface-raised, rgba(16, 24, 38, 0.86));
      border: 1px solid var(--border-subtle, rgba(255, 255, 255, 0.09));
    }

    .rev-item {
      display: flex;
      flex-direction: column;
      align-items: center;
      text-align: center;
      padding: 4px 8px;
      border-right: 1px solid rgba(255, 255, 255, 0.06);
    }

    .rev-item:last-child { border-right: none; }
    .rev-label { font-size: 0.7rem; color: var(--ag-text-muted); text-transform: uppercase; letter-spacing: 0.5px; }
    .rev-label i { margin-right: 4px; }
    .rev-val { font-family: var(--ag-font-display); font-size: 1.25rem; font-weight: 800; margin: 4px 0 2px; font-variant-numeric: tabular-nums; }
    .rev-inr { font-size: 0.72rem; color: var(--ag-text-muted); }

    .cyan { color: #00e5c3; font-weight: 600; }
    .purple { color: #a78bfa; font-weight: 600; }
    .gold { color: #fbbf24; font-weight: 600; }
    .lime { color: #84cc16; font-weight: 600; }
    .pink { color: #f472b6; font-weight: 600; }

    /* Operations Grid */
    .ops-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 18px;
    }

    .panel-card {
      background: var(--surface-raised, rgba(16, 24, 38, 0.86));
      border: 1px solid var(--border-subtle, rgba(255, 255, 255, 0.09));
      border-radius: 16px;
      padding: 20px;
      box-shadow: var(--abhi-raised-shadow, 0 8px 24px rgba(0, 0, 0, 0.28));
    }

    .card-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      margin-bottom: 16px;
    }

    .head-right { display: flex; align-items: center; gap: 12px; }
    .card-title { font-weight: 700; font-size: 0.98rem; color: var(--text-primary, #f8fafc); display: inline-flex; align-items: center; gap: 8px; }
    .card-count { font-size: 0.74rem; color: var(--ag-text-muted); background: rgba(255, 255, 255, 0.05); padding: 3px 10px; border-radius: 999px; }
    .card-link { font-size: 0.78rem; font-weight: 600; color: #38bdf8; text-decoration: none; }
    .card-link:hover { text-decoration: underline; }

    .status-badge { font-size: 0.72rem; font-weight: 700; padding: 4px 12px; border-radius: 999px; }
    .badge-idle { background: rgba(148, 163, 184, 0.14); color: #cbd5e1; }
    .badge-running { background: rgba(59, 130, 246, 0.18); color: #60a5fa; }
    .badge-completed { background: rgba(16, 185, 129, 0.18); color: #34d399; }
    .badge-failed { background: rgba(239, 68, 68, 0.18); color: #f87171; }

    .progress-bar-wrap { height: 4px; background: rgba(255, 255, 255, 0.07); border-radius: 4px; margin-bottom: 14px; overflow: hidden; }
    .progress-fill { height: 100%; background: linear-gradient(90deg, #00e5c3, #3b82f6); transition: width 0.4s ease; }

    .steps-list { display: flex; flex-direction: column; gap: 8px; max-height: 240px; overflow-y: auto; }
    .step-row { display: flex; align-items: center; gap: 10px; padding: 8px 0; border-bottom: 1px solid rgba(255, 255, 255, 0.05); }
    .step-row:last-child { border-bottom: none; }
    .step-icon { width: 26px; height: 26px; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: 0.72rem; flex-shrink: 0; }
    .step-completed { background: rgba(16, 185, 129, 0.16); color: #34d399; }
    .step-running { background: rgba(59, 130, 246, 0.16); color: #60a5fa; }
    .step-pending { background: rgba(148, 163, 184, 0.12); color: #94a3b8; }
    .step-failed { background: rgba(239, 68, 68, 0.16); color: #f87171; }
    .step-info { flex: 1; }
    .step-name { display: block; font-size: 0.83rem; font-weight: 600; color: var(--text-primary, #f8fafc); }
    .step-msg { display: block; font-size: 0.72rem; color: var(--ag-text-muted); margin-top: 2px; }
    .step-empty { color: var(--ag-text-muted); font-size: 0.84rem; text-align: center; padding: 36px 16px; display: flex; flex-direction: column; align-items: center; gap: 8px; }
    .step-empty i { font-size: 1.5rem; color: #00e5c3; }

    .chart-svg { width: 100%; height: 175px; }
    .chart-empty { text-align: center; color: var(--ag-text-muted); padding: 48px 16px; font-size: 0.84rem; }

    /* Structured Table */
    .table-wrap { overflow-x: auto; }
    .data-table { width: 100%; border-collapse: collapse; }
    .data-table th {
      text-align: left;
      padding: 10px 12px;
      font-size: 0.72rem;
      text-transform: uppercase;
      letter-spacing: 0.5px;
      color: var(--ag-text-muted);
      border-bottom: 1px solid rgba(255, 255, 255, 0.08);
    }
    .data-table td {
      padding: 11px 12px;
      font-size: 0.83rem;
      color: var(--text-primary, #f8fafc);
      border-bottom: 1px solid rgba(255, 255, 255, 0.05);
      vertical-align: middle;
    }
    .data-table tr:hover td { background: rgba(255, 255, 255, 0.03); }
    .data-table th.num, .data-table td.num { text-align: right; font-variant-numeric: tabular-nums; }
    .muted { color: var(--ag-text-muted); font-size: 0.78rem; white-space: nowrap; }

    .vid-cell { display: flex; align-items: center; gap: 12px; min-width: 240px; max-width: 440px; }
    .vid-thumb {
      width: 58px;
      height: 36px;
      border-radius: 7px;
      background: linear-gradient(135deg, rgba(0, 229, 195, 0.14), rgba(124, 58, 237, 0.12));
      display: flex;
      align-items: center;
      justify-content: center;
      flex-shrink: 0;
      background-size: cover;
      background-position: center;
      color: #00e5c3;
      font-size: 0.75rem;
    }
    .vid-title { font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .vid-link { color: var(--ag-text-muted); transition: color 0.18s; }
    .vid-link:hover { color: #00e5c3; }

    /* Trending Topics Grid */
    .topics-grid {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 12px;
    }
    .topic-row {
      display: flex;
      align-items: center;
      gap: 12px;
      padding: 12px;
      border-radius: 12px;
      background: rgba(255, 255, 255, 0.03);
      border: 1px solid rgba(255, 255, 255, 0.06);
      transition: border-color 0.2s;
    }
    .topic-row:hover { border-color: rgba(245, 158, 11, 0.35); }
    .topic-rank { width: 38px; height: 38px; border-radius: 10px; display: flex; align-items: center; justify-content: center; font-weight: 800; font-size: 0.85rem; flex-shrink: 0; }
    .rank-1 { background: rgba(251, 191, 36, 0.18); color: #fbbf24; border: 1px solid rgba(251, 191, 36, 0.35); }
    .rank-2 { background: rgba(0, 229, 195, 0.16); color: #00e5c3; border: 1px solid rgba(0, 229, 195, 0.3); }
    .rank-3, .rank-4, .rank-5, .rank-6 { background: rgba(124, 58, 237, 0.15); color: #a78bfa; border: 1px solid rgba(124, 58, 237, 0.25); }
    .topic-info { flex: 1; min-width: 0; }
    .topic-title { display: block; font-size: 0.83rem; font-weight: 600; color: var(--text-primary, #f8fafc); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .topic-tags { display: flex; gap: 5px; margin-top: 6px; flex-wrap: wrap; }
    .tag { font-size: 0.68rem; padding: 2px 8px; border-radius: 999px; background: rgba(0, 229, 195, 0.1); color: #5eead4; border: 1px solid rgba(0, 229, 195, 0.18); }
    .topic-status { font-size: 0.68rem; font-weight: 700; padding: 3px 10px; border-radius: 999px; flex-shrink: 0; text-transform: uppercase; }
    .ts-hot { background: rgba(239, 68, 68, 0.16); color: #f87171; }
    .ts-trending { background: rgba(251, 191, 36, 0.16); color: #fbbf24; }
    .ts-new { background: rgba(16, 185, 129, 0.16); color: #34d399; }

    .loading-bar { height: 4px; background: rgba(255, 255, 255, 0.06); border-radius: 4px; overflow: hidden; }
    .loading-fill { height: 100%; width: 60%; background: linear-gradient(90deg, #00e5c3, #3b82f6); animation: ag-shimmer 1.5s infinite; background-size: 200% 100%; }
    .loading-text { color: var(--ag-text-muted); font-size: 0.85rem; text-align: center; padding: 14px 0; margin: 0; }
    .error-banner { background: rgba(239, 68, 68, 0.12); border: 1px solid rgba(239, 68, 68, 0.3); color: #fca5a5; padding: 12px 18px; border-radius: 12px; font-size: 0.85rem; }
    .empty-state { text-align: center; color: var(--ag-text-muted); padding: 32px; font-size: 0.85rem; }
    .empty-state i { margin-right: 6px; }

    @media (max-width: 1180px) {
      .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
      .rev-strip { grid-template-columns: repeat(3, minmax(0, 1fr)); }
      .topics-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    }
    @media (max-width: 820px) {
      .ops-grid, .topics-grid, .rev-strip { grid-template-columns: 1fr; }
      .rev-item { border-right: none; border-bottom: 1px solid rgba(255, 255, 255, 0.06); padding: 8px 0; }
      .rev-item:last-child { border-bottom: none; }
    }
    @media (max-width: 560px) {
      .kpi-grid { grid-template-columns: 1fr; }
    }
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
