import { Component, effect, ChangeDetectorRef } from '@angular/core';
import { CommonModule } from '@angular/common';
import { GlassCardComponent } from '../shared/components/glass-card/glass-card.component';
import { StatusPillComponent } from '../shared/components/status-pill/status-pill.component';
import { StatCardComponent } from '../shared/components/stat-card/stat-card.component';
import { EarningsService } from '../services/earnings.service';
import { KpiData, EarningsOverview, VideoEarnings, PayoutRecord, RevenueSource, MonthlyRevenue } from '../models/interfaces';

@Component({
  selector: 'ag-earnings',
  standalone: true,
  imports: [CommonModule, GlassCardComponent, StatusPillComponent, StatCardComponent],
  template: `
    <div class="earnings">
      <!-- Header -->
      <div class="earnings__header ag-animate-fade">
        <div>
          <h1 class="earnings__title ag-gradient-text">Earnings & Revenue</h1>
          <p class="earnings__subtitle">Monetization insights for BLAST channel</p>
        </div>
        <div class="ag-flex ag-gap-md">
          <div class="adsense-status" [class.adsense-status--connected]="earningsService.overview().adSenseConnected">
            <i class="fas" [ngClass]="earningsService.overview().adSenseConnected ? 'fa-link' : 'fa-unlink'"></i>
            {{ earningsService.overview().adSenseConnected ? 'AdSense Connected' : 'AdSense Disconnected' }}
          </div>
          <button class="ag-btn ag-btn-gold"><i class="fas fa-sync-alt"></i> Sync Revenue</button>
        </div>
      </div>

      <!-- Revenue KPI Cards -->
      <div class="earnings__kpis">
        <ag-stat-card *ngFor="let kpi of kpis; let i = index"
                      [data]="kpi"
                      [class]="'ag-stagger-' + (i + 1)">
        </ag-stat-card>
      </div>

      <!-- Revenue Charts Row -->
      <div class="earnings__charts">
        <!-- Daily Revenue Chart -->
        <ag-glass-card title="Daily Revenue" subtitle="Last 90 days trend" class="ag-animate-slide ag-stagger-2">
          <div class="chart-container">
            <div class="chart-value-labels">
              <span>$50</span><span>$35</span><span>$20</span><span>$5</span>
            </div>
            <svg viewBox="0 0 500 200" class="revenue-chart" preserveAspectRatio="none">
              <defs>
                <linearGradient id="revGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stop-color="#00e5c3" stop-opacity="0.3"/>
                  <stop offset="50%" stop-color="#7c3aed" stop-opacity="0.15"/>
                  <stop offset="100%" stop-color="#ec4899" stop-opacity="0"/>
                </linearGradient>
                <linearGradient id="revLine" x1="0" y1="0" x2="1" y2="0">
                  <stop offset="0%" stop-color="#00e5c3"/>
                  <stop offset="50%" stop-color="#7c3aed"/>
                  <stop offset="100%" stop-color="#ec4899"/>
                </linearGradient>
              </defs>
              <polyline [attr.points]="dailyRevFill" fill="url(#revGrad)" stroke="none"/>
              <polyline [attr.points]="dailyRevLine" fill="none" stroke="url(#revLine)" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>
            </svg>
          </div>
        </ag-glass-card>

        <!-- Monthly Revenue Chart -->
        <ag-glass-card title="Monthly Revenue" subtitle="12-month overview" class="ag-animate-slide ag-stagger-3">
          <div class="chart-container bar-chart">
            <div class="bar-chart__bars">
              <div class="bar-chart__item" *ngFor="let m of earningsService.monthlyData(); let i = index">
                <div class="bar-chart__bar" [style.height.%]="getBarHeight(m.revenue)" [style.background]="getBarGradient(i)">
                  <span class="bar-chart__value">{{'$'}}{{ m.revenue | number:'1.0-0' }}</span>
                </div>
                <span class="bar-chart__label">{{ m.month }}</span>
              </div>
            </div>
          </div>
        </ag-glass-card>
      </div>

      <!-- Revenue Sources & Goal -->
      <div class="earnings__row">
        <!-- Revenue Sources (Donut) -->
        <ag-glass-card title="Revenue Sources" subtitle="Breakdown by type" class="ag-animate-slide ag-stagger-4">
          <div class="sources-container">
            <div class="donut-chart">
              <svg viewBox="0 0 200 200" class="donut-svg">
                <circle *ngFor="let source of earningsService.revenueSources(); let i = index"
                  cx="100" cy="100" r="70" fill="none"
                  [attr.stroke]="source.color"
                  stroke-width="28"
                  [attr.stroke-dasharray]="getDonutDash(source.percentage)"
                  [attr.stroke-dashoffset]="getDonutOffset(i)"
                  stroke-linecap="round"
                  class="donut-segment"
                />
                <text x="100" y="95" text-anchor="middle" class="donut-total-label">Total</text>
                <text x="100" y="120" text-anchor="middle" class="donut-total-value">{{'$'}}{{ earningsService.overview().totalRevenue | number:'1.0-0' }}</text>
              </svg>
            </div>
            <div class="sources-legend">
              <div class="source-item" *ngFor="let source of earningsService.revenueSources()">
                <div class="source-item__dot" [style.background]="source.color"></div>
                <div class="source-item__info">
                  <span class="source-item__name"><i class="fas {{ source.icon }}"></i> {{ source.source }}</span>
                  <span class="source-item__amount">{{'$'}}{{ source.amount | number:'1.2-2' }} ({{ source.percentage }}%)</span>
                </div>
              </div>
            </div>
          </div>
        </ag-glass-card>

        <!-- Monthly Goal -->
        <ag-glass-card title="Monthly Goal" subtitle="Progress this month" class="ag-animate-slide ag-stagger-5">
          <div class="goal-container">
            <div class="goal-ring">
              <svg viewBox="0 0 160 160" class="goal-svg">
                <defs>
                  <linearGradient id="goalGrad" x1="0" y1="0" x2="1" y2="1">
                    <stop offset="0%" stop-color="#00e5c3"/>
                    <stop offset="50%" stop-color="#7c3aed"/>
                    <stop offset="100%" stop-color="#ec4899"/>
                  </linearGradient>
                </defs>
                <circle cx="80" cy="80" r="65" fill="none" stroke="rgba(255,255,255,0.06)" stroke-width="12"/>
                <circle cx="80" cy="80" r="65" fill="none" stroke="url(#goalGrad)" stroke-width="12"
                  [attr.stroke-dasharray]="goalDash" stroke-dashoffset="0" stroke-linecap="round"
                  transform="rotate(-90 80 80)" class="goal-progress"/>
                <text x="80" y="75" text-anchor="middle" class="goal-percent">{{ earningsService.overview().monthlyGoalProgress | number:'1.0-0' }}%</text>
                <text x="80" y="100" text-anchor="middle" class="goal-label">of {{'$'}}{{ earningsService.overview().monthlyGoal | number:'1.0-0' }}</text>
              </svg>
            </div>
            <div class="goal-stats">
              <div class="goal-stat">
                <span class="goal-stat__label">Earned</span>
                <span class="goal-stat__value ag-text-accent">{{'$'}}{{ earningsService.overview().monthlyRevenue | number:'1.2-2' }}</span>
              </div>
              <div class="goal-stat">
                <span class="goal-stat__label">In INR</span>
                <span class="goal-stat__value ag-text-gold">₹{{ earningsService.overview().monthlyRevenueINR | number:'1.0-0' }}</span>
              </div>
              <div class="goal-stat">
                <span class="goal-stat__label">Remaining</span>
                <span class="goal-stat__value ag-text-pink">{{'$'}}{{ earningsService.overview().monthlyGoal - earningsService.overview().monthlyRevenue | number:'1.2-2' }}</span>
              </div>
              <div class="goal-stat">
                <span class="goal-stat__label">Next Payout</span>
                <span class="goal-stat__value">{{ earningsService.overview().payoutDate | date }}</span>
              </div>
            </div>
          </div>
        </ag-glass-card>
      </div>

      <!-- Per-Video Earnings Table -->
      <ag-glass-card title="Video Earnings" subtitle="Revenue per video" class="ag-animate-slide ag-stagger-6">
        <div class="earnings-table-wrap">
          <table class="earnings-table">
            <thead>
              <tr>
                <th>Video</th>
                <th>Views</th>
                <th>Revenue (USD)</th>
                <th>Revenue (INR)</th>
                <th>CPM</th>
                <th>RPM</th>
                <th>Ad Types</th>
              </tr>
            </thead>
            <tbody>
              @for (v of earningsService.videoEarnings(); track v.videoId) {
                <tr>
                  <td class="earnings-table__title">
                    <div class="earnings-table__thumb"><i class="fas fa-play"></i></div>
                    {{ v.title }}
                  </td>
                  <td>{{ v.views | number }}</td>
                  <td class="earnings-table__usd">{{'$'}}{{ v.estimatedRevenue | number:'1.2-2' }}</td>
                  <td class="earnings-table__inr">₹{{ v.estimatedRevenueINR | number:'1.0-0' }}</td>
                  <td><span class="ag-badge ag-badge-accent">{{'$'}}{{ v.cpm | number:'1.2-2' }}</span></td>
                  <td><span class="ag-badge ag-badge-pink">{{'$'}}{{ v.rpm | number:'1.2-2' }}</span></td>
                  <td>
                    <span class="ag-badge ag-badge-info" *ngFor="let ad of v.adTypes" style="margin: 2px;">{{ ad }}</span>
                  </td>
                </tr>
              }
            </tbody>
          </table>
        </div>
      </ag-glass-card>

      <!-- Payout History -->
      <ag-glass-card title="Payout History" subtitle="Past payments and upcoming" class="ag-animate-slide ag-stagger-7">
        <div class="payout-list">
          <div class="payout-item" *ngFor="let p of earningsService.payouts()" [class.payout-item--pending]="p.status === 'pending'">
            <div class="payout-item__icon" [class]="'payout-item__icon--' + p.status">
              <i class="fas" [ngClass]="p.status === 'paid' ? 'fa-check-circle' : p.status === 'processing' ? 'fa-spinner fa-spin' : 'fa-clock'"></i>
            </div>
            <div class="payout-item__info">
              <span class="payout-item__ref">{{ p.reference }}</span>
              <span class="payout-item__method">{{ p.method }} · {{ p.date }}</span>
            </div>
            <div class="payout-item__amounts">
              <span class="payout-item__usd">{{'$'}}{{ p.amount | number:'1.2-2' }}</span>
              <span class="payout-item__inr">₹{{ p.amountINR | number:'1.0-0' }}</span>
            </div>
            <ag-status-pill [status]="p.status" [showDot]="true"></ag-status-pill>
          </div>
        </div>
      </ag-glass-card>
    </div>
  `,
  styles: [`
    .earnings {
      &__header {
        display: flex; align-items: center; justify-content: space-between;
        margin-bottom: var(--ag-spacing-xl); flex-wrap: wrap; gap: var(--ag-spacing-md);
      }
      &__title { font-family: var(--ag-font-display); font-size: 2rem; font-weight: 800; }
      &__subtitle { color: var(--ag-text-muted); font-size: 0.9rem; margin-top: 4px; }
      &__kpis {
        display: grid; grid-template-columns: repeat(5, 1fr);
        gap: var(--ag-spacing-lg); margin-bottom: var(--ag-spacing-xl);
      }
      &__charts {
        display: grid; grid-template-columns: 1.5fr 1fr;
        gap: var(--ag-spacing-lg); margin-bottom: var(--ag-spacing-lg);
      }
      &__row {
        display: grid; grid-template-columns: 1fr 1fr;
        gap: var(--ag-spacing-lg); margin-bottom: var(--ag-spacing-lg);
      }
    }

    .adsense-status {
      display: flex; align-items: center; gap: 8px;
      padding: 8px 16px; border-radius: var(--ag-radius-pill);
      font-size: 0.82rem; font-weight: 600;
      background: rgba(239, 68, 68, 0.1); color: var(--ag-accent-error);
      border: 1px solid rgba(239, 68, 68, 0.2);
      &--connected {
        background: rgba(16, 185, 129, 0.1); color: var(--ag-accent-success);
        border: 1px solid rgba(16, 185, 129, 0.2);
      }
    }

    /* Charts */
    .chart-container {
      height: 220px; position: relative;
      .revenue-chart { width: 100%; height: 200px; }
      .chart-value-labels {
        position: absolute; left: 0; top: 0; bottom: 20px;
        display: flex; flex-direction: column; justify-content: space-between;
        span { font-size: 0.65rem; color: var(--ag-text-muted); }
      }
    }

    /* Bar chart */
    .bar-chart {
      height: auto !important;
      &__bars {
        display: flex; align-items: flex-end; gap: 8px;
        height: 200px; padding-top: 20px;
      }
      &__item {
        flex: 1; display: flex; flex-direction: column;
        align-items: center; gap: 6px;
      }
      &__bar {
        width: 100%; border-radius: 6px 6px 0 0;
        min-height: 8px; position: relative;
        transition: height 0.5s ease;
      }
      &__value {
        position: absolute; top: -20px; left: 50%;
        transform: translateX(-50%); font-size: 0.6rem;
        color: var(--ag-text-muted); white-space: nowrap;
        opacity: 0; transition: opacity 0.3s;
      }
      &__item:hover &__value { opacity: 1; }
      &__label { font-size: 0.7rem; color: var(--ag-text-muted); }
    }

    /* Donut */
    .sources-container {
      display: flex; align-items: center; gap: 24px;
    }
    .donut-chart { flex-shrink: 0; }
    .donut-svg { width: 180px; height: 180px; }
    .donut-segment { transition: stroke-dashoffset 0.5s ease; }
    .donut-total-label { fill: var(--ag-text-muted); font-size: 14px; font-weight: 500; }
    .donut-total-value { fill: var(--ag-text-primary); font-size: 22px; font-weight: 700; font-family: var(--ag-font-display); }
    .sources-legend { flex: 1; display: flex; flex-direction: column; gap: 10px; }
    .source-item {
      display: flex; align-items: center; gap: 10px;
      padding: 8px 10px; border-radius: var(--ag-radius-md);
      background: rgba(255,255,255,0.02); transition: background 0.2s;
      &:hover { background: rgba(255,255,255,0.05); }
      &__dot { width: 10px; height: 10px; border-radius: 50%; flex-shrink: 0; }
      &__info { display: flex; flex-direction: column; }
      &__name { font-size: 0.82rem; font-weight: 500; i { margin-right: 6px; opacity: 0.7; } }
      &__amount { font-size: 0.72rem; color: var(--ag-text-muted); }
    }

    /* Goal */
    .goal-container { display: flex; flex-direction: column; align-items: center; gap: 20px; }
    .goal-svg { width: 160px; height: 160px; }
    .goal-progress { transition: stroke-dasharray 1s ease; }
    .goal-percent { fill: var(--ag-text-primary); font-size: 28px; font-weight: 800; font-family: var(--ag-font-display); }
    .goal-label { fill: var(--ag-text-muted); font-size: 13px; }
    .goal-stats {
      display: grid; grid-template-columns: 1fr 1fr; gap: 12px; width: 100%;
    }
    .goal-stat {
      display: flex; flex-direction: column; align-items: center;
      padding: 10px; border-radius: var(--ag-radius-md);
      background: rgba(255,255,255,0.02); border: 1px solid var(--ag-border-subtle);
      &__label { font-size: 0.72rem; color: var(--ag-text-muted); }
      &__value { font-size: 0.95rem; font-weight: 700; margin-top: 2px; }
    }

    /* Earnings Table */
    .earnings-table-wrap { overflow-x: auto; }
    .earnings-table {
      width: 100%; border-collapse: collapse;
      th, td {
        padding: 12px 14px; text-align: left; font-size: 0.82rem;
        border-bottom: 1px solid var(--ag-border-subtle);
      }
      th { color: var(--ag-text-muted); font-weight: 600; font-size: 0.75rem; text-transform: uppercase; letter-spacing: 0.5px; }
      tr:hover td { background: rgba(255,255,255,0.02); }
      &__title {
        display: flex; align-items: center; gap: 12px; min-width: 220px; font-weight: 500;
      }
      &__thumb {
        width: 44px; height: 28px; border-radius: 4px;
        background: linear-gradient(135deg, rgba(0, 229, 195, 0.15), rgba(124, 58, 237, 0.1));
        display: flex; align-items: center; justify-content: center;
        color: var(--ag-accent-primary); font-size: 0.65rem; flex-shrink: 0;
      }
      &__usd { color: var(--ag-accent-primary); font-weight: 600; }
      &__inr { color: var(--ag-accent-gold); font-weight: 600; }
    }

    /* Payouts */
    .payout-list { display: flex; flex-direction: column; gap: 10px; }
    .payout-item {
      display: flex; align-items: center; gap: 14px;
      padding: 14px; border-radius: var(--ag-radius-md);
      border: 1px solid var(--ag-border-subtle);
      transition: all var(--ag-transition-fast);
      &:hover { border-color: var(--ag-border-active); background: rgba(255,255,255,0.02); }
      &--pending { border-color: rgba(251, 191, 36, 0.2); background: rgba(251, 191, 36, 0.03); }
      &__icon {
        width: 38px; height: 38px; border-radius: 50%;
        display: flex; align-items: center; justify-content: center; flex-shrink: 0;
        &--paid { background: rgba(16, 185, 129, 0.12); color: #10b981; }
        &--pending { background: rgba(251, 191, 36, 0.12); color: #fbbf24; }
        &--processing { background: rgba(59, 130, 246, 0.12); color: #3b82f6; }
      }
      &__info { flex: 1; }
      &__ref { font-weight: 600; font-size: 0.88rem; display: block; }
      &__method { font-size: 0.75rem; color: var(--ag-text-muted); }
      &__amounts { text-align: right; }
      &__usd { font-weight: 700; font-size: 0.95rem; display: block; color: var(--ag-accent-primary); }
      &__inr { font-size: 0.78rem; color: var(--ag-accent-gold); }
    }

    @media (max-width: 1400px) {
      .earnings__kpis { grid-template-columns: repeat(3, 1fr); }
    }
    @media (max-width: 1024px) {
      .earnings__kpis { grid-template-columns: repeat(2, 1fr); }
      .earnings__charts, .earnings__row { grid-template-columns: 1fr; }
      .sources-container { flex-direction: column; }
    }
    @media (max-width: 768px) {
      .earnings__kpis { grid-template-columns: 1fr; }
    }
  `]
})
export class EarningsComponent {
  kpis: KpiData[] = [];
  dailyRevLine = '';
  dailyRevFill = '';
  goalDash = '';
  private cumulativeOffsets: number[] = [];

  constructor(public earningsService: EarningsService) {
    effect(() => {
      const overview = this.earningsService.overview();
      const monthlyData = this.earningsService.monthlyData();
      
      if (monthlyData.length > 0) {
        this.buildKpis(overview);
        this.buildDailyChart();
        this.buildGoalRing(overview);
        this.calculateDonutOffsets();
      }
    });
  }

  private buildKpis(overview: EarningsOverview): void {
    this.kpis = [
      { label: 'Total Revenue', value: overview.totalRevenue, change: overview.revenueChange, changeType: 'up', icon: 'fa-dollar-sign', color: '#00e5c3' },
      { label: 'Monthly Revenue', value: overview.monthlyRevenue, change: 18.5, changeType: 'up', icon: 'fa-calendar-check', color: '#7c3aed' },
      { label: 'Today Revenue', value: overview.todayRevenue, change: 12.3, changeType: 'up', icon: 'fa-bolt', color: '#f59e0b' },
      { label: 'CPM ($)', value: overview.cpm, change: overview.cpmChange, changeType: 'up', icon: 'fa-chart-bar', color: '#06b6d4' },
      { label: 'RPM ($)', value: overview.rpm, change: overview.rpmChange, changeType: 'down', icon: 'fa-chart-pie', color: '#ec4899' }
    ];
  }

  private buildDailyChart(): void {
    const chart = this.earningsService.getDailyRevenueChart();
    const max = Math.max(...chart.data, 1);
    const points = chart.data.map((v, i) => {
      const x = (i / Math.max(chart.data.length - 1, 1)) * 500;
      const y = 190 - (v / max) * 175;
      return `${x},${y}`;
    });
    this.dailyRevLine = points.join(' ');
    this.dailyRevFill = points.join(' ') + ' 500,190 0,190';
  }

  private buildGoalRing(overview: EarningsOverview): void {
    const circumference = 2 * Math.PI * 65;
    const filled = (overview.monthlyGoalProgress / 100) * circumference;
    this.goalDash = `${filled} ${circumference - filled}`;
  }

  private calculateDonutOffsets(): void {
    const circumference = 2 * Math.PI * 70;
    let cumulative = 0;
    this.cumulativeOffsets = this.earningsService.revenueSources().map(s => {
      const offset = cumulative;
      cumulative += (s.percentage / 100) * circumference;
      return offset;
    });
  }

  getDonutDash(percentage: number): string {
    const c = 2 * Math.PI * 70;
    const segment = (percentage / 100) * c;
    return `${segment - 4} ${c - segment + 4}`;
  }

  getDonutOffset(index: number): number {
    const c = 2 * Math.PI * 70;
    return -(this.cumulativeOffsets[index] || 0) + c * 0.25;
  }

  getBarHeight(revenue: number): number {
    const max = Math.max(...this.earningsService.monthlyData().map(m => m.revenue));
    return Math.max((revenue / max) * 100, 5);
  }

  getBarGradient(index: number): string {
    const gradients = [
      'linear-gradient(180deg, #00e5c3, #059669)',
      'linear-gradient(180deg, #7c3aed, #4c1d95)',
      'linear-gradient(180deg, #06b6d4, #0e7490)',
      'linear-gradient(180deg, #ec4899, #be185d)',
      'linear-gradient(180deg, #f59e0b, #d97706)',
      'linear-gradient(180deg, #6366f1, #4338ca)',
      'linear-gradient(180deg, #84cc16, #4d7c0f)',
      'linear-gradient(180deg, #f43f5e, #be123c)',
      'linear-gradient(180deg, #00e5c3, #7c3aed)',
      'linear-gradient(180deg, #06b6d4, #ec4899)',
      'linear-gradient(180deg, #f59e0b, #6366f1)',
      'linear-gradient(180deg, #84cc16, #f43f5e)',
    ];
    return gradients[index % gradients.length];
  }
}
