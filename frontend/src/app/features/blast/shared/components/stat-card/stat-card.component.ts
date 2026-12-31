import { Component, Input, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { KpiData } from '../../../models/interfaces';

@Component({
  selector: 'ag-stat-card',
  standalone: true,
  imports: [CommonModule],
  template: `
    <div class="stat-card ag-animate-fade" [style.--accent]="data.color">
      <div class="stat-card__icon">
        <i class="fas {{ data.icon }}"></i>
      </div>
      <div class="stat-card__content">
        <span class="stat-card__label">{{ data.label }}</span>
        <div class="stat-card__value">{{ animatedValue | number:'1.0-0' }}</div>
        <div class="stat-card__change" [class.stat-card__change--up]="data.changeType === 'up'" [class.stat-card__change--down]="data.changeType === 'down'">
          <i class="fas" [ngClass]="data.changeType === 'up' ? 'fa-arrow-up' : 'fa-arrow-down'"></i>
          {{ data.change > 0 ? '+' : '' }}{{ data.change }}%
          <span class="stat-card__period">vs last 30d</span>
        </div>
      </div>
      <div class="stat-card__sparkline">
        <svg viewBox="0 0 80 30" preserveAspectRatio="none">
          <polyline [attr.points]="sparklinePoints" fill="none" [attr.stroke]="data.color" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
          <polyline [attr.points]="sparklinePoints" fill="url(#sparkGrad)" stroke="none" opacity="0.15"/>
          <defs>
            <linearGradient id="sparkGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" [attr.stop-color]="data.color" stop-opacity="0.4"/>
              <stop offset="100%" stop-color="transparent" stop-opacity="0"/>
            </linearGradient>
          </defs>
        </svg>
      </div>
    </div>
  `,
  styles: [`
    .stat-card {
      background: var(--ag-glass-bg);
      backdrop-filter: blur(var(--ag-glass-blur));
      border: 1px solid var(--ag-glass-border);
      border-radius: var(--ag-radius-lg);
      padding: 20px;
      display: flex;
      align-items: flex-start;
      gap: 16px;
      position: relative;
      overflow: hidden;
      transition: all var(--ag-transition-normal);

      &::before {
        content: '';
        position: absolute;
        top: 0;
        left: 0;
        width: 3px;
        height: 100%;
        background: var(--accent);
        border-radius: 0 3px 3px 0;
      }

      &:hover {
        border-color: rgba(255,255,255,0.12);
        transform: translateY(-2px);
        box-shadow: 0 0 25px color-mix(in srgb, var(--accent) 20%, transparent);
      }

      &__icon {
        width: 44px;
        height: 44px;
        border-radius: var(--ag-radius-md);
        background: color-mix(in srgb, var(--accent) 12%, transparent);
        display: flex;
        align-items: center;
        justify-content: center;
        color: var(--accent);
        font-size: 1.1rem;
        flex-shrink: 0;
      }

      &__content {
        flex: 1;
        min-width: 0;
      }

      &__label {
        font-size: 0.78rem;
        color: var(--ag-text-muted);
        text-transform: uppercase;
        letter-spacing: 0.5px;
        font-weight: 500;
      }

      &__value {
        font-family: var(--ag-font-display);
        font-size: 1.75rem;
        font-weight: 700;
        color: var(--ag-text-primary);
        line-height: 1.2;
        margin: 4px 0;
      }

      &__change {
        font-size: 0.78rem;
        font-weight: 600;
        display: flex;
        align-items: center;
        gap: 4px;

        &--up { color: var(--ag-accent-success); }
        &--down { color: var(--ag-accent-error); }

        i { font-size: 0.65rem; }
      }

      &__period {
        color: var(--ag-text-muted);
        font-weight: 400;
        margin-left: 4px;
      }

      &__sparkline {
        width: 80px;
        height: 30px;
        flex-shrink: 0;
        align-self: flex-end;
        opacity: 0.8;
        svg { width: 100%; height: 100%; }
      }
    }
  `]
})
export class StatCardComponent implements OnInit {
  @Input() data!: KpiData;
  animatedValue = 0;
  sparklinePoints = '';

  ngOnInit(): void {
    this.generateSparkline();
    this.animateCounter();
  }

  private generateSparkline(): void {
    const points: string[] = [];
    const count = 12;
    for (let i = 0; i < count; i++) {
      const x = (i / (count - 1)) * 80;
      const y = 25 - (Math.random() * 18 + 4);
      points.push(`${x},${y}`);
    }
    // Close the shape for fill
    const fillPoints = [...points, `80,30`, `0,30`];
    this.sparklinePoints = points.join(' ');
  }

  private animateCounter(): void {
    const duration = 1200;
    const steps = 40;
    const increment = this.data.value / steps;
    let current = 0;
    const interval = setInterval(() => {
      current += increment;
      if (current >= this.data.value) {
        this.animatedValue = this.data.value;
        clearInterval(interval);
      } else {
        this.animatedValue = Math.round(current);
      }
    }, duration / steps);
  }
}
