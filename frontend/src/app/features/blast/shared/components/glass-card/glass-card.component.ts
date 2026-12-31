import { Component, Input } from '@angular/core';
import { CommonModule } from '@angular/common';

@Component({
  selector: 'ag-glass-card',
  standalone: true,
  imports: [CommonModule],
  template: `
    <div class="glass-card" [class.glass-card--hoverable]="hoverable" [class.glass-card--accent]="accent" [ngStyle]="{'padding': padding}">
      <div class="glass-card__header" *ngIf="title">
        <h3 class="glass-card__title">{{ title }}</h3>
        <span class="glass-card__subtitle" *ngIf="subtitle">{{ subtitle }}</span>
      </div>
      <ng-content></ng-content>
    </div>
  `,
  styles: [`
    .glass-card {
      background: var(--ag-glass-bg);
      backdrop-filter: blur(var(--ag-glass-blur));
      -webkit-backdrop-filter: blur(var(--ag-glass-blur));
      border: 1px solid var(--ag-glass-border);
      border-radius: var(--ag-radius-lg);
      padding: var(--ag-spacing-lg);
      transition: all var(--ag-transition-normal);
      position: relative;
      overflow: hidden;

      &::before {
        content: '';
        position: absolute;
        top: 0;
        left: 0;
        right: 0;
        height: 1px;
        background: linear-gradient(90deg, transparent, rgba(255,255,255,0.1), transparent);
      }

      &--hoverable:hover {
        border-color: var(--ag-border-active);
        box-shadow: var(--ag-shadow-glow);
        transform: translateY(-2px);
      }

      &--accent {
        border-color: rgba(0, 229, 195, 0.15);
        &::before {
          background: linear-gradient(90deg, transparent, rgba(0, 229, 195, 0.3), transparent);
        }
      }

      &__header {
        margin-bottom: var(--ag-spacing-md);
      }
      &__title {
        font-family: var(--ag-font-display);
        font-size: 1.1rem;
        font-weight: 600;
        color: var(--ag-text-primary);
      }
      &__subtitle {
        font-size: 0.8rem;
        color: var(--ag-text-muted);
        margin-top: 2px;
        display: block;
      }
    }
  `]
})
export class GlassCardComponent {
  @Input() title = '';
  @Input() subtitle = '';
  @Input() hoverable = false;
  @Input() accent = false;
  @Input() padding = 'var(--ag-spacing-lg)';
}
