import { Component, Input } from '@angular/core';
import { CommonModule } from '@angular/common';

@Component({
  selector: 'ag-waveform',
  standalone: true,
  imports: [CommonModule],
  template: `
    <div class="waveform" [class.waveform--active]="active" [class.waveform--large]="size === 'large'">
      <div class="waveform__bar" *ngFor="let bar of bars; let i = index" [style.animation-delay]="(i * 0.1) + 's'" [style.height.px]="active ? bar : 3"></div>
    </div>
  `,
  styles: [`
    .waveform {
      display: flex;
      align-items: center;
      gap: 3px;
      height: 24px;

      &--large {
        height: 40px;
        gap: 4px;
        .waveform__bar {
          width: 4px;
        }
      }

      &__bar {
        width: 3px;
        background: var(--ag-accent-primary);
        border-radius: 2px;
        transition: height 0.3s ease;
        min-height: 3px;
      }

      &--active .waveform__bar {
        animation: ag-waveform 0.8s ease-in-out infinite alternate;
      }
    }
  `]
})
export class WaveformComponent {
  @Input() active = false;
  @Input() size: 'small' | 'large' = 'small';
  bars = [8, 14, 6, 18, 10, 16, 8, 12, 20, 6, 14, 10];
}
