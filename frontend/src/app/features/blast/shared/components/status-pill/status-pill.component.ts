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

      &__dot {
        width: 6px;
        height: 6px;
        border-radius: 50%;
        flex-shrink: 0;
      }

      &--completed {
        background: rgba(16, 185, 129, 0.12);
        color: #10b981;
        .status-pill__dot { background: #10b981; }
      }
      &--running {
        background: rgba(59, 130, 246, 0.12);
        color: #3b82f6;
        .status-pill__dot { background: #3b82f6; animation: ag-pulse 1.5s infinite; }
      }
      &--pending {
        background: rgba(161, 161, 181, 0.1);
        color: #6b6b80;
        .status-pill__dot { background: #6b6b80; }
      }
      &--failed {
        background: rgba(239, 68, 68, 0.12);
        color: #ef4444;
        .status-pill__dot { background: #ef4444; }
      }
      &--published {
        background: rgba(0, 229, 195, 0.12);
        color: #00e5c3;
        .status-pill__dot { background: #00e5c3; }
      }
      &--draft {
        background: rgba(245, 158, 11, 0.12);
        color: #f59e0b;
        .status-pill__dot { background: #f59e0b; }
      }
      &--rendering {
        background: rgba(124, 58, 237, 0.12);
        color: #7c3aed;
        .status-pill__dot { background: #7c3aed; animation: ag-pulse 1.5s infinite; }
      }
      &--uploading {
        background: rgba(6, 182, 212, 0.12);
        color: #06b6d4;
        .status-pill__dot { background: #06b6d4; animation: ag-pulse 1.5s infinite; }
      }
      &--approved {
        background: rgba(16, 185, 129, 0.12);
        color: #10b981;
        .status-pill__dot { background: #10b981; }
      }
      &--rejected {
        background: rgba(239, 68, 68, 0.12);
        color: #ef4444;
        .status-pill__dot { background: #ef4444; }
      }
      &--new {
        background: rgba(0, 229, 195, 0.12);
        color: #00e5c3;
        .status-pill__dot { background: #00e5c3; }
      }
      &--selected {
        background: rgba(59, 130, 246, 0.12);
        color: #3b82f6;
        .status-pill__dot { background: #3b82f6; }
      }
    }
  `]
})
export class StatusPillComponent {
  @Input() status: string = 'pending';
  @Input() label: string = '';
  @Input() showDot: boolean = true;
}
