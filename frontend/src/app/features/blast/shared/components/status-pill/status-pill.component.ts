import { Component, Input } from '@angular/core';
import { CommonModule } from '@angular/common';

@Component({
  selector: 'ag-status-pill',
  standalone: true,
  imports: [CommonModule],
  template: `
    <span class="status-pill" [ngClass]="'status-pill--' + status">
      <span class="status-pill__dot" *ngIf="showDot"></span>
      {{ label || status }}
    </span>
  `,
  styles: [`
    .status-pill {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 4px 12px;
      border-radius: var(--ag-radius-pill);
      font-size: 0.75rem;
      font-weight: 600;
      letter-spacing: 0.3px;
      text-transform: capitalize;
    }
    .status-pill__dot {
      width: 6px;
      height: 6px;
      border-radius: 50%;
      flex-shrink: 0;
    }
    .status-pill--completed, .status-pill--approved { background: rgba(16, 185, 129, 0.14); color: #10b981; }
    .status-pill--completed .status-pill__dot, .status-pill--approved .status-pill__dot { background: #10b981; }
    .status-pill--running { background: rgba(59, 130, 246, 0.14); color: #3b82f6; }
    .status-pill--running .status-pill__dot { background: #3b82f6; animation: ag-pulse 1.5s infinite; }
    .status-pill--pending { background: rgba(148, 163, 184, 0.12); color: #94a3b8; }
    .status-pill--pending .status-pill__dot { background: #94a3b8; }
    .status-pill--failed, .status-pill--rejected { background: rgba(239, 68, 68, 0.14); color: #ef4444; }
    .status-pill--failed .status-pill__dot, .status-pill--rejected .status-pill__dot { background: #ef4444; }
    .status-pill--published, .status-pill--new { background: rgba(0, 229, 195, 0.14); color: #00e5c3; }
    .status-pill--published .status-pill__dot, .status-pill--new .status-pill__dot { background: #00e5c3; }
    .status-pill--draft { background: rgba(245, 158, 11, 0.14); color: #f59e0b; }
    .status-pill--draft .status-pill__dot { background: #f59e0b; }
    .status-pill--rendering { background: rgba(124, 58, 237, 0.14); color: #a78bfa; }
    .status-pill--rendering .status-pill__dot { background: #a78bfa; animation: ag-pulse 1.5s infinite; }
    .status-pill--uploading { background: rgba(6, 182, 212, 0.14); color: #06b6d4; }
    .status-pill--uploading .status-pill__dot { background: #06b6d4; animation: ag-pulse 1.5s infinite; }
    .status-pill--selected { background: rgba(59, 130, 246, 0.14); color: #3b82f6; }
    .status-pill--selected .status-pill__dot { background: #3b82f6; }
  `]
})
export class StatusPillComponent {
  @Input() status: string = 'pending';
  @Input() label: string = '';
  @Input() showDot: boolean = true;
}
