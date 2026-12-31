import { Component } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterModule } from '@angular/router';

@Component({
  selector: 'app-blast-shell',
  standalone: true,
  imports: [CommonModule, RouterModule],
  template: `
<div class="blast-shell">
  <div class="blast-content">
    <router-outlet></router-outlet>
  </div>
  <nav class="blast-bottom-bar" aria-label="Blast Navigation">
    <a routerLink="/blast/dashboard" routerLinkActive="active">📊 Dashboard</a>
    <a routerLink="/blast/studio" routerLinkActive="active">🎥 AI Studio</a>
    <a routerLink="/blast/gallery" routerLinkActive="active">🎬 Gallery</a>
    <a routerLink="/blast/analytics" routerLinkActive="active">📈 Analytics</a>
    <a routerLink="/blast/content-studio" routerLinkActive="active">✍️ Content</a>
    <a routerLink="/blast/calendar" routerLinkActive="active">📅 Calendar</a>
    <a routerLink="/blast/repurposing" routerLinkActive="active">✂️ Repurpose</a>
    <a routerLink="/blast/drive-videos" routerLinkActive="active">☁️ Drive</a>
    <a routerLink="/blast/earnings" routerLinkActive="active">💰 Earnings</a>
    <a routerLink="/blast/payouts" routerLinkActive="active">🏦 Payouts</a>
    <a routerLink="/blast/settings" routerLinkActive="active">⚙️ Settings</a>
  </nav>
</div>
  `,
  styles: [`
    .blast-shell { display: flex; flex-direction: column; min-height: calc(100vh - 64px); }
    .blast-content { flex: 1; padding-bottom: 68px; }
    .blast-bottom-bar {
      position: sticky; bottom: 0; z-index: 900;
      display: flex; align-items: center; gap: 6px; overflow-x: auto;
      padding: 10px 16px;
      background: rgba(10, 15, 28, 0.94);
      backdrop-filter: blur(18px);
      border-top: 1px solid rgba(56, 189, 248, 0.22);
    }
    .blast-bottom-bar a {
      color: #94a3b8; text-decoration: none; font-size: 0.78rem; font-weight: 600;
      padding: 7px 12px; border-radius: 10px; white-space: nowrap;
      border: 1px solid transparent; transition: all 0.15s;
    }
    .blast-bottom-bar a:hover { color: #f8fafc; background: rgba(255,255,255,0.06); }
    .blast-bottom-bar a.active {
      color: #fff; background: linear-gradient(135deg, rgba(239,68,68,0.28), rgba(245,158,11,0.28));
      border-color: rgba(245,158,11,0.5);
    }
  `]
})
export class BlastShellComponent {}
