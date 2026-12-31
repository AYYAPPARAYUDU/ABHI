import { Component } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterModule } from '@angular/router';
import { AnalyticsService } from './services/analytics.service';

@Component({
  selector: 'app-blast-shell',
  standalone: true,
  imports: [CommonModule, RouterModule],
  template: `
<div class="blast-shell">
  <!-- Executive Channel Header (Matches ABHI Native UI) -->
  <header class="blast-exec-header">
    <div class="blast-brand">
      <div class="blast-logo-badge">
        <i class="fas fa-bolt"></i>
      </div>
      <div>
        <div class="blast-brand-row">
          <h2 class="blast-brand-title">BLAST // YOUTUBE AI STUDIO</h2>
          <span class="blast-live-pill">
            <span class="blast-live-dot"></span>
            &#64;BLAST.5 LIVE
          </span>
        </div>
        <p class="blast-brand-sub">Unified Content Generation · 3D Blender &amp; SDXL-Turbo · Analytics &amp; Revenue OS</p>
      </div>
    </div>

    <div class="blast-header-right">
      @if (analyticsSvc.channelStats(); as s) {
        <div class="blast-mini-stats font-monospace">
          <span class="mini-pill"><i class="fas fa-eye text-info"></i> {{ (s.totalViews || 0) | number }} views</span>
          <span class="mini-pill"><i class="fas fa-users text-primary"></i> {{ (s.totalSubs || 0) | number }} subs</span>
          <span class="mini-pill"><i class="fas fa-film text-warning"></i> {{ (s.videoCount || 0) | number }} videos</span>
        </div>
      }
      <button type="button" class="blast-hdr-btn" (click)="analyticsSvc.loadAll(true)" title="Sync Live YouTube Data">
        <i class="fas fa-sync-alt"></i>
        <span>Sync</span>
      </button>
      <a routerLink="/" class="blast-hdr-btn blast-hdr-btn--home" title="Back to ABHI Sovereign OS">
        <i class="fas fa-arrow-left"></i>
        <span>ABHI OS</span>
      </a>
    </div>
  </header>

  <!-- Main Blast Workspace -->
  <main class="blast-content">
    <router-outlet></router-outlet>
  </main>

  <!-- Sticky Docked Bottom Navbar -->
  <div class="blast-bottom-dock">
    <nav class="blast-bottom-bar" aria-label="Blast Navigation">
      <a routerLink="/blast/dashboard" routerLinkActive="active">
        <i class="fas fa-gauge-high"></i><span>Dashboard</span>
      </a>
      <a routerLink="/blast/studio" routerLinkActive="active">
        <i class="fas fa-wand-magic-sparkles"></i><span>AI Studio</span>
      </a>
      <a routerLink="/blast/gallery" routerLinkActive="active">
        <i class="fas fa-photo-film"></i><span>Gallery</span>
      </a>
      <a routerLink="/blast/analytics" routerLinkActive="active">
        <i class="fas fa-chart-line"></i><span>Analytics</span>
      </a>
      <a routerLink="/blast/content-studio" routerLinkActive="active">
        <i class="fas fa-pen-nib"></i><span>Content</span>
      </a>
      <a routerLink="/blast/calendar" routerLinkActive="active">
        <i class="fas fa-calendar-days"></i><span>Calendar</span>
      </a>
      <a routerLink="/blast/repurposing" routerLinkActive="active">
        <i class="fas fa-scissors"></i><span>Repurpose</span>
      </a>
      <a routerLink="/blast/drive-videos" routerLinkActive="active">
        <i class="fas fa-cloud-arrow-up"></i><span>Drive</span>
      </a>
      <a routerLink="/blast/earnings" routerLinkActive="active">
        <i class="fas fa-sack-dollar"></i><span>Earnings</span>
      </a>
      <a routerLink="/blast/payouts" routerLinkActive="active">
        <i class="fas fa-building-columns"></i><span>Payouts</span>
      </a>
      <a routerLink="/blast/settings" routerLinkActive="active">
        <i class="fas fa-sliders"></i><span>Settings</span>
      </a>
    </nav>
  </div>
</div>
  `,
  styles: [`
    .blast-shell {
      display: flex;
      flex-direction: column;
      min-height: calc(100vh - 64px);
      width: 100%;
      max-width: 1560px;
      margin: 0 auto;
      padding: 18px 24px 12px;
      gap: 18px;
    }

    .blast-exec-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 14px;
      padding: 14px 20px;
      border-radius: 16px;
      background: var(--surface-raised, rgba(16, 24, 38, 0.88));
      border: 1px solid var(--border-subtle, rgba(255, 255, 255, 0.1));
      box-shadow: var(--abhi-raised-shadow, 0 8px 28px rgba(0, 0, 0, 0.35));
      backdrop-filter: blur(18px);
    }

    .blast-brand {
      display: flex;
      align-items: center;
      gap: 14px;
    }

    .blast-logo-badge {
      width: 42px;
      height: 42px;
      border-radius: 12px;
      display: flex;
      align-items: center;
      justify-content: center;
      background: linear-gradient(135deg, rgba(239, 68, 68, 0.25), rgba(245, 158, 11, 0.22));
      border: 1px solid rgba(245, 158, 11, 0.45);
      color: #fbbf24;
      font-size: 1.15rem;
      flex-shrink: 0;
    }

    .blast-brand-row {
      display: flex;
      align-items: center;
      gap: 10px;
      flex-wrap: wrap;
    }

    .blast-brand-title {
      margin: 0;
      font-family: var(--ag-font-display);
      font-size: 1rem;
      font-weight: 800;
      letter-spacing: 0.6px;
      color: var(--text-primary, #f8fafc);
    }

    .blast-live-pill {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 3px 10px;
      border-radius: 999px;
      font-size: 0.7rem;
      font-weight: 700;
      letter-spacing: 0.5px;
      background: rgba(16, 185, 129, 0.14);
      color: #34d399;
      border: 1px solid rgba(16, 185, 129, 0.3);
    }

    .blast-live-dot {
      width: 7px;
      height: 7px;
      border-radius: 50%;
      background: #10b981;
      box-shadow: 0 0 8px #10b981;
      animation: ag-pulse 2s infinite;
    }

    .blast-brand-sub {
      margin: 2px 0 0;
      font-size: 0.76rem;
      color: var(--text-muted, #94a3b8);
    }

    .blast-header-right {
      display: flex;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
    }

    .blast-mini-stats {
      display: flex;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
    }

    .mini-pill {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 5px 11px;
      border-radius: 999px;
      font-size: 0.74rem;
      font-weight: 600;
      background: rgba(255, 255, 255, 0.04);
      border: 1px solid var(--border-subtle, rgba(255, 255, 255, 0.08));
      color: var(--text-secondary, #cbd5e1);
    }

    .blast-hdr-btn {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 7px 13px;
      border-radius: 10px;
      font-size: 0.78rem;
      font-weight: 600;
      text-decoration: none;
      cursor: pointer;
      color: var(--text-primary, #f8fafc);
      background: rgba(255, 255, 255, 0.05);
      border: 1px solid var(--border-subtle, rgba(255, 255, 255, 0.12));
      transition: all 0.18s ease;
    }

    .blast-hdr-btn:hover {
      background: rgba(255, 255, 255, 0.1);
      border-color: var(--accent-primary, #00e5c3);
    }

    .blast-hdr-btn--home {
      background: linear-gradient(135deg, rgba(0, 229, 195, 0.16), rgba(56, 189, 248, 0.14));
      border-color: rgba(0, 229, 195, 0.32);
      color: #5eead4;
    }

    .blast-content {
      flex: 1;
      padding-bottom: 24px;
      min-width: 0;
    }

    .blast-bottom-dock {
      position: sticky;
      bottom: 12px;
      z-index: 900;
      display: flex;
      justify-content: center;
      width: 100%;
      pointer-events: none;
    }

    .blast-bottom-bar {
      pointer-events: auto;
      display: flex;
      align-items: center;
      gap: 4px;
      max-width: 100%;
      overflow-x: auto;
      padding: 8px 10px;
      border-radius: 16px;
      background: rgba(11, 17, 26, 0.92);
      backdrop-filter: blur(22px);
      -webkit-backdrop-filter: blur(22px);
      border: 1px solid rgba(255, 255, 255, 0.12);
      box-shadow: 0 14px 36px rgba(0, 0, 0, 0.55), 0 0 24px rgba(0, 229, 195, 0.08);
      scrollbar-width: none;
    }

    .blast-bottom-bar::-webkit-scrollbar {
      display: none;
    }

    .blast-bottom-bar a {
      display: inline-flex;
      align-items: center;
      gap: 7px;
      color: var(--text-muted, #94a3b8);
      text-decoration: none;
      font-size: 0.78rem;
      font-weight: 600;
      padding: 8px 12px;
      border-radius: 11px;
      white-space: nowrap;
      border: 1px solid transparent;
      transition: all 0.18s ease;
    }

    .blast-bottom-bar a i {
      font-size: 0.85rem;
    }

    .blast-bottom-bar a:hover {
      color: var(--text-primary, #f8fafc);
      background: rgba(255, 255, 255, 0.06);
    }

    .blast-bottom-bar a.active {
      color: #ffffff;
      background: linear-gradient(135deg, rgba(239, 68, 68, 0.28), rgba(245, 158, 11, 0.24));
      border-color: rgba(245, 158, 11, 0.55);
      box-shadow: 0 4px 14px rgba(245, 158, 11, 0.2);
    }

    .blast-bottom-bar a.active i {
      color: #fbbf24;
    }

    @media (max-width: 768px) {
      .blast-shell { padding: 12px 12px 10px; }
      .blast-mini-stats { display: none; }
      .blast-bottom-bar a span { font-size: 0.72rem; }
    }
  `]
})
export class BlastShellComponent {
  constructor(public analyticsSvc: AnalyticsService) {}
}
