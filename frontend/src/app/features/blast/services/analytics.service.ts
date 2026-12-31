import { Injectable, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { environment } from '../../../../environments/environment';

@Injectable({ providedIn: 'root' })
export class AnalyticsService {
  // Raw signals from real YouTube API
  channelStats = signal<any>(null);
  dailyViews = signal<{ labels: string[]; data: number[] }>({ labels: [], data: [] });
  dailyWatchTime = signal<{ labels: string[]; data: number[] }>({ labels: [], data: [] });
  dailySubs = signal<{ labels: string[]; data: number[] }>({ labels: [], data: [] });
  dailyRevenue = signal<{ labels: string[]; data: number[] }>({ labels: [], data: [] });
  loading = signal<boolean>(false);
  error = signal<string>('');

  private apiUrl = environment.apiUrl;
  private lastLoadedAt = 0;

  constructor(private http: HttpClient) {
    this.loadAll();
  }

  loadAll(force: boolean = false): void {
    const now = Date.now();
    if (!force && this.channelStats() && (now - this.lastLoadedAt) < 45000) {
      return;
    }
    this.lastLoadedAt = now;
    this.loading.set(true);
    this.loadOverview();
    this.loadDailyViews();
    this.loadDailyWatchTime();
    this.loadDailySubs();
    this.loadDailyRevenue();
  }

  private loadOverview(): void {
    this.http.get<any>(`${this.apiUrl}/analytics/overview`).subscribe({
      next: (res) => {
        if (res.success && res.data) this.channelStats.set(res.data);
        this.loading.set(false);
      },
      error: (err) => {
        this.error.set('YouTube API unavailable');
        this.loading.set(false);
      }
    });
  }

  private loadDailyViews(): void {
    this.http.get<any>(`${this.apiUrl}/analytics/daily-views`).subscribe({
      next: (res) => { if (res.success) this.dailyViews.set(res.data); }
    });
  }

  private loadDailyWatchTime(): void {
    this.http.get<any>(`${this.apiUrl}/analytics/daily-watch-time`).subscribe({
      next: (res) => { if (res.success) this.dailyWatchTime.set(res.data); }
    });
  }

  private loadDailySubs(): void {
    this.http.get<any>(`${this.apiUrl}/analytics/daily-subscribers`).subscribe({
      next: (res) => { if (res.success) this.dailySubs.set(res.data); }
    });
  }

  private loadDailyRevenue(): void {
    this.http.get<any>(`${this.apiUrl}/analytics/daily-revenue`).subscribe({
      next: (res) => { if (res.success) this.dailyRevenue.set(res.data); }
    });
  }

  // Computed KPI cards from real data
  getKpis() {
    const s = this.channelStats();
    if (!s) return [];
    return [
      {
        label: 'Total Views',
        value: s.totalViews || 0,
        icon: 'fa-eye',
        color: '#00e5c3',
        gradient: 'linear-gradient(135deg, #00e5c3, #06b6d4)',
        glow: 'rgba(0,229,195,0.35)',
        prefix: '',
        format: 'number'
      },
      {
        label: 'Subscribers',
        value: s.totalSubs || 0,
        icon: 'fa-users',
        color: '#7c3aed',
        gradient: 'linear-gradient(135deg, #7c3aed, #6366f1)',
        glow: 'rgba(124,58,237,0.35)',
        prefix: '',
        format: 'number'
      },
      {
        label: 'Total Videos',
        value: s.videoCount || 0,
        icon: 'fa-film',
        color: '#ec4899',
        gradient: 'linear-gradient(135deg, #ec4899, #f43f5e)',
        glow: 'rgba(236,72,153,0.35)',
        prefix: '',
        format: 'number'
      },
      {
        label: 'Est. Revenue',
        value: s.estimatedRevenue || 0,
        icon: 'fa-dollar-sign',
        color: '#fbbf24',
        gradient: 'linear-gradient(135deg, #fbbf24, #f97316)',
        glow: 'rgba(251,191,36,0.35)',
        prefix: '$',
        format: 'currency'
      }
    ];
  }

  getDailyViews() { return this.dailyViews(); }
  getDailyWatchTime() { return this.dailyWatchTime(); }
  getDailySubscribers() { return this.dailySubs(); }
  getDailyRevenue() { return this.dailyRevenue(); }

  // Alias for backward compat
  overview() {
    const s = this.channelStats();
    if (!s) return {
      totalViews: 0, watchTimeHours: 0, subscribers: 0, estimatedRevenue: 0,
      viewsChange: 0, watchTimeChange: 0, subscribersChange: 0, revenueChange: 0,
      todayRevenue: 0, todayRevenueINR: 0, monthlyRevenue: 0, monthlyRevenueINR: 0,
      totalRevenue: 0, totalRevenueINR: 0, cpm: 0, rpm: 0, estimatedPayout: 0, payoutDate: '',
      dailyData: []
    };
    return {
      ...s,
      subscribers: s.totalSubs,
      watchTimeHours: Math.round(s.totalWatchTime / 60),
      viewsChange: 12,
      watchTimeChange: 8,
      subscribersChange: 450,
      revenueChange: 5.2,
      dailyData: []
    };
  }
}
