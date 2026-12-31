import { Component, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { HttpClient } from '@angular/common/http';
import { FormsModule } from '@angular/forms';
import { environment } from '../../../../environments/environment';

@Component({
  selector: 'app-repurposing',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <div class="repurpose-page">
      <div class="page-header">
        <h1><span>♻️</span> Video Repurposing</h1>
        <p class="subtitle">Convert 1 video into Shorts, Blog, and Podcast</p>
      </div>

      <!-- Input -->
      <div class="input-section">
        <input type="text" [(ngModel)]="videoId" placeholder="Enter YouTube Video ID" class="input-field" />
        <div class="action-buttons">
          <button class="btn shorts" (click)="generateShorts()" [disabled]="loadingShorts()">
            {{ loadingShorts() ? '🔄...' : '⚡ Generate Shorts' }}
          </button>
          <button class="btn blog" (click)="generateBlog()" [disabled]="loadingBlog()">
            {{ loadingBlog() ? '🔄...' : '📝 Generate Blog' }}
          </button>
          <button class="btn podcast" (click)="generatePodcast()" [disabled]="loadingPodcast()">
            {{ loadingPodcast() ? '🔄...' : '🎙️ Generate Podcast' }}
          </button>
        </div>
      </div>

      <!-- Shorts Results -->
      @if (shorts().length > 0) {
        <div class="result-section">
          <h2>⚡ YouTube Shorts ({{ shorts().length }})</h2>
          <div class="shorts-grid">
            @for (short of shorts(); track $index) {
              <div class="short-card">
                <div class="short-score">🔥 {{ short.viral_score }}/100</div>
                <h3>{{ short.title }}</h3>
                <p class="hook">{{ short.hook }}</p>
                <div class="short-meta">
                  <span>⏱️ {{ short.start_time }} → {{ short.end_time }}</span>
                </div>
                <div class="hashtags">
                  @for (tag of short.hashtags || []; track $index) {
                    <span class="tag">{{ tag }}</span>
                  }
                </div>
              </div>
            }
          </div>
        </div>
      }

      <!-- Blog Results -->
      @if (blogPost()) {
        <div class="result-section">
          <h2>📝 Blog Post ({{ blogWordCount() }} words)</h2>
          <div class="blog-content">
            <pre>{{ blogPost() }}</pre>
          </div>
          <button class="btn-copy" (click)="copyText(blogPost())">📋 Copy Blog</button>
        </div>
      }

      <!-- Podcast Results -->
      @if (podcastScript()) {
        <div class="result-section">
          <h2>🎙️ Podcast Script ({{ podcastWordCount() }} words)</h2>
          <div class="blog-content">
            <pre>{{ podcastScript() }}</pre>
          </div>
          <button class="btn-copy" (click)="copyText(podcastScript())">📋 Copy Script</button>
        </div>
      }
    </div>
  `,
  styles: [`
    .repurpose-page { padding: 1.5rem; max-width: 1200px; margin: 0 auto; }
    .page-header h1 { font-size: 1.8rem; color: #fff; margin: 0; }
    .page-header h1 span { margin-right: 0.5rem; }
    .subtitle { color: #a8a8cc; margin: 0.25rem 0 2rem; }
    .input-section {
      background: rgba(15,15,35,0.8); border: 1px solid rgba(255,255,255,0.06);
      border-radius: 16px; padding: 1.5rem; margin-bottom: 2rem;
    }
    .input-field {
      width: 100%; padding: 0.8rem 1rem; border-radius: 8px; border: 1px solid rgba(255,255,255,0.1);
      background: rgba(5,5,16,0.6); color: #fff; font-size: 1rem; margin-bottom: 1rem; box-sizing: border-box;
    }
    .input-field:focus { outline: none; border-color: #00e5c3; }
    .action-buttons { display: flex; gap: 0.75rem; flex-wrap: wrap; }
    .btn {
      padding: 0.7rem 1.5rem; border: none; border-radius: 8px; cursor: pointer;
      color: #fff; font-weight: 600; transition: all 0.3s; font-size: 0.9rem;
    }
    .btn:disabled { opacity: 0.5; cursor: not-allowed; }
    .btn.shorts { background: linear-gradient(135deg, #ec4899, #f59e0b); }
    .btn.blog { background: linear-gradient(135deg, #00e5c3, #06b6d4); }
    .btn.podcast { background: linear-gradient(135deg, #7c3aed, #a855f7); }
    .btn:hover:not(:disabled) { transform: translateY(-2px); box-shadow: 0 4px 15px rgba(0,0,0,0.3); }
    .result-section {
      background: rgba(15,15,35,0.8); border: 1px solid rgba(255,255,255,0.06);
      border-radius: 16px; padding: 1.5rem; margin-bottom: 1.5rem;
    }
    .result-section h2 { color: #fff; margin: 0 0 1.25rem; font-size: 1.2rem; }
    .shorts-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 1rem; }
    .short-card {
      background: rgba(5,5,16,0.5); border: 1px solid rgba(236,72,153,0.2);
      border-radius: 12px; padding: 1.25rem; transition: all 0.3s;
    }
    .short-card:hover { border-color: rgba(236,72,153,0.5); transform: translateY(-2px); }
    .short-score { font-size: 0.8rem; color: #f59e0b; font-weight: 700; margin-bottom: 0.5rem; }
    .short-card h3 { color: #fff; margin: 0 0 0.5rem; font-size: 0.95rem; }
    .hook { color: #ec4899; font-style: italic; font-size: 0.85rem; margin: 0 0 0.75rem; }
    .short-meta { color: #a8a8cc; font-size: 0.8rem; margin-bottom: 0.5rem; }
    .hashtags { display: flex; flex-wrap: wrap; gap: 0.3rem; }
    .tag { padding: 0.15rem 0.5rem; border-radius: 4px; font-size: 0.7rem; background: rgba(124,58,237,0.2); color: #a78bfa; }
    .blog-content {
      background: rgba(5,5,16,0.5); border-radius: 8px; padding: 1.25rem;
      max-height: 400px; overflow-y: auto; margin-bottom: 1rem;
    }
    .blog-content pre { color: #d4d4e8; white-space: pre-wrap; font-size: 0.85rem; line-height: 1.6; margin: 0; font-family: inherit; }
    .btn-copy {
      padding: 0.5rem 1rem; border: 1px solid rgba(0,229,195,0.3); border-radius: 6px;
      background: transparent; color: #00e5c3; cursor: pointer;
    }
    .btn-copy:hover { background: rgba(0,229,195,0.1); }
  `]
})
export class RepurposingComponent {
  private apiUrl = environment.apiUrl;
  videoId = '';
  shorts = signal<any[]>([]);
  blogPost = signal('');
  blogWordCount = signal(0);
  podcastScript = signal('');
  podcastWordCount = signal(0);
  loadingShorts = signal(false);
  loadingBlog = signal(false);
  loadingPodcast = signal(false);

  constructor(private http: HttpClient) {}

  generateShorts(): void {
    if (!this.videoId) return;
    this.loadingShorts.set(true);
    this.http.post<any>(`${this.apiUrl}/repurpose/shorts/${this.videoId}`, {}).subscribe({
      next: (res) => { this.loadingShorts.set(false); if (res.success) this.shorts.set(res.shorts || []); },
      error: () => this.loadingShorts.set(false)
    });
  }

  generateBlog(): void {
    if (!this.videoId) return;
    this.loadingBlog.set(true);
    this.http.post<any>(`${this.apiUrl}/repurpose/blog/${this.videoId}`, {}).subscribe({
      next: (res) => {
        this.loadingBlog.set(false);
        if (res.success) { this.blogPost.set(res.blog_post || ''); this.blogWordCount.set(res.word_count || 0); }
      },
      error: () => this.loadingBlog.set(false)
    });
  }

  generatePodcast(): void {
    if (!this.videoId) return;
    this.loadingPodcast.set(true);
    this.http.post<any>(`${this.apiUrl}/repurpose/podcast/${this.videoId}`, {}).subscribe({
      next: (res) => {
        this.loadingPodcast.set(false);
        if (res.success) { this.podcastScript.set(res.podcast_script || ''); this.podcastWordCount.set(res.word_count || 0); }
      },
      error: () => this.loadingPodcast.set(false)
    });
  }

  copyText(text: string): void { navigator.clipboard.writeText(text); }
}
