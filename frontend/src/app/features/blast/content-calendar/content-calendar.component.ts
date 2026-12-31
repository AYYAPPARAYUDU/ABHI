import { Component, OnInit, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { HttpClient } from '@angular/common/http';
import { FormsModule } from '@angular/forms';
import { environment } from '../../../../environments/environment';

@Component({
  selector: 'app-content-calendar',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <div class="calendar-page">
      <div class="page-header">
        <div>
          <h1><span>📅</span> Content Calendar</h1>
          <p class="subtitle">AI-optimized {{ days }}-day content plan for BLAST channel</p>
        </div>
        <div class="header-actions">
          <select [(ngModel)]="days" class="select-field">
            <option [value]="7">7 Days</option>
            <option [value]="14">14 Days</option>
            <option [value]="30">30 Days</option>
          </select>
          <button class="btn-primary" (click)="generateCalendar()" [disabled]="loading()">
            {{ loading() ? '🔄 Generating...' : '🤖 Generate Calendar' }}
          </button>
        </div>
      </div>

      <!-- Next Video Suggestion -->
      <div class="suggest-card" *ngIf="suggestion()">
        <div class="suggest-badge">🔥 AI Recommendation</div>
        <h3>{{ suggestion().topic }}</h3>
        <p>{{ suggestion().reason }}</p>
        <div class="suggest-meta">
          <span>👁️ ~{{ suggestion().estimated_views?.toLocaleString() }} views</span>
          <span>⏰ {{ suggestion().optimal_time }}</span>
        </div>
      </div>

      <!-- Calendar Grid -->
      @if (calendar().length > 0) {
        <div class="calendar-grid">
          @for (item of calendar(); track $index) {
            <div class="calendar-card" [class]="'type-' + item.content_type">
              <div class="card-date">
                <span class="day-name">{{ getDayName(item.date) }}</span>
                <span class="date">{{ formatDate(item.date) }}</span>
              </div>
              <div class="card-body">
                <div class="card-type-badge">{{ getTypeIcon(item.content_type) }} {{ item.content_type }}</div>
                <h3>{{ item.video_title }}</h3>
                <p class="topic">{{ item.topic }}</p>
                <div class="card-meta">
                  <span>⏱️ {{ item.target_duration }}min</span>
                  <span>👁️ ~{{ item.predicted_views?.toLocaleString() }}</span>
                  <span>⏰ {{ item.upload_time }}</span>
                </div>
                @if (item.keywords?.length) {
                  <div class="keywords">
                    @for (kw of item.keywords?.slice(0, 3); track $index) {
                      <span class="keyword-tag">{{ kw }}</span>
                    }
                  </div>
                }
                @if (item.trending_reason) {
                  <p class="trending">💡 {{ item.trending_reason }}</p>
                }
              </div>
            </div>
          }
        </div>
      } @else if (!loading()) {
        <div class="empty-state">
          <div class="empty-icon">📅</div>
          <h3>No Calendar Generated Yet</h3>
          <p>Click "Generate Calendar" to create an AI-optimized content plan</p>
        </div>
      }
    </div>
  `,
  styles: [`
    .calendar-page { padding: 1.5rem; max-width: 1400px; margin: 0 auto; }
    .page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 2rem; flex-wrap: wrap; gap: 1rem; }
    .page-header h1 { font-size: 1.8rem; color: #fff; margin: 0; }
    .page-header h1 span { margin-right: 0.5rem; }
    .subtitle { color: #a8a8cc; margin: 0.25rem 0 0; }
    .header-actions { display: flex; gap: 0.75rem; align-items: center; }
    .select-field {
      padding: 0.65rem 1rem; border-radius: 8px; border: 1px solid rgba(255,255,255,0.1);
      background: rgba(15,15,35,0.9); color: #fff; font-size: 0.9rem; cursor: pointer;
    }
    .btn-primary {
      padding: 0.7rem 1.5rem; border: none; border-radius: 8px; cursor: pointer;
      background: linear-gradient(135deg, #00e5c3, #7c3aed); color: #fff; font-weight: 600;
      transition: all 0.3s;
    }
    .btn-primary:hover { transform: translateY(-2px); box-shadow: 0 4px 20px rgba(0,229,195,0.3); }
    .btn-primary:disabled { opacity: 0.6; cursor: not-allowed; transform: none; }
    .suggest-card {
      background: linear-gradient(135deg, rgba(0,229,195,0.08), rgba(124,58,237,0.08));
      border: 1px solid rgba(0,229,195,0.3); border-radius: 16px; padding: 1.5rem; margin-bottom: 2rem;
    }
    .suggest-badge { font-size: 0.75rem; color: #00e5c3; text-transform: uppercase; letter-spacing: 1px; margin-bottom: 0.5rem; font-weight: 700; }
    .suggest-card h3 { color: #fff; margin: 0 0 0.5rem; font-size: 1.2rem; }
    .suggest-card p { color: #a8a8cc; margin: 0 0 0.75rem; }
    .suggest-meta { display: flex; gap: 1.5rem; color: #8888bb; font-size: 0.85rem; }
    .calendar-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(320px, 1fr)); gap: 1rem; }
    .calendar-card {
      background: rgba(15,15,35,0.8); border: 1px solid rgba(255,255,255,0.06);
      border-radius: 12px; overflow: hidden; transition: all 0.3s;
    }
    .calendar-card:hover { border-color: rgba(0,229,195,0.3); transform: translateY(-2px); }
    .card-date {
      padding: 0.75rem 1.25rem; background: rgba(0,229,195,0.05);
      display: flex; justify-content: space-between; align-items: center;
    }
    .day-name { color: #00e5c3; font-weight: 600; font-size: 0.85rem; }
    .date { color: #a8a8cc; font-size: 0.8rem; }
    .card-body { padding: 1.25rem; }
    .card-type-badge {
      display: inline-block; padding: 0.2rem 0.6rem; border-radius: 12px;
      font-size: 0.7rem; background: rgba(124,58,237,0.2); color: #a78bfa;
      text-transform: uppercase; letter-spacing: 0.5px; margin-bottom: 0.5rem;
    }
    .card-body h3 { color: #fff; margin: 0 0 0.4rem; font-size: 0.95rem; line-height: 1.3; }
    .topic { color: #a8a8cc; font-size: 0.85rem; margin: 0 0 0.75rem; }
    .card-meta { display: flex; flex-wrap: wrap; gap: 0.75rem; font-size: 0.8rem; color: #8888bb; margin-bottom: 0.75rem; }
    .keywords { display: flex; flex-wrap: wrap; gap: 0.4rem; margin-bottom: 0.5rem; }
    .keyword-tag {
      padding: 0.15rem 0.5rem; border-radius: 4px; font-size: 0.7rem;
      background: rgba(0,229,195,0.1); color: #00e5c3; border: 1px solid rgba(0,229,195,0.2);
    }
    .trending { color: #f59e0b; font-size: 0.8rem; margin: 0; font-style: italic; }
    .type-tutorial { border-left: 3px solid #00e5c3; }
    .type-news { border-left: 3px solid #f59e0b; }
    .type-deep-dive { border-left: 3px solid #7c3aed; }
    .type-short { border-left: 3px solid #ec4899; }
    .empty-state { text-align: center; padding: 4rem 2rem; }
    .empty-icon { font-size: 4rem; margin-bottom: 1rem; }
    .empty-state h3 { color: #fff; margin: 0 0 0.5rem; }
    .empty-state p { color: #a8a8cc; }
  `]
})
export class ContentCalendarComponent implements OnInit {
  private apiUrl = environment.apiUrl;
  days = 30;
  calendar = signal<any[]>([]);
  suggestion = signal<any>(null);
  loading = signal(false);

  constructor(private http: HttpClient) {}

  ngOnInit(): void {
    this.loadCalendar();
    this.loadSuggestion();
  }

  loadCalendar(): void {
    this.http.get<any>(`${this.apiUrl}/calendar/current`).subscribe({
      next: (res) => { if (res.success && res.data?.length) this.calendar.set(res.data); }
    });
  }

  loadSuggestion(): void {
    this.http.get<any>(`${this.apiUrl}/calendar/suggest-next`).subscribe({
      next: (res) => { if (res.success) this.suggestion.set(res.data); }
    });
  }

  generateCalendar(): void {
    this.loading.set(true);
    this.http.post<any>(`${this.apiUrl}/calendar/generate`, { days: +this.days, niche: 'tech', upload_frequency: 3 }).subscribe({
      next: (res) => { this.loading.set(false); if (res.success) this.calendar.set(res.data || []); },
      error: () => this.loading.set(false)
    });
  }

  getDayName(date: string): string {
    try { return new Date(date).toLocaleDateString('en', { weekday: 'long' }); } catch { return ''; }
  }
  formatDate(date: string): string {
    try { return new Date(date).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' }); } catch { return date; }
  }
  getTypeIcon(type: string): string {
    const icons: any = { tutorial: '📚', news: '📰', 'deep-dive': '🔬', short: '⚡', entertainment: '🎮' };
    return icons[type] || '🎬';
  }
}
