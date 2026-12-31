import { Component, OnInit, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { HttpClient } from '@angular/common/http';
import { RouterLink } from '@angular/router';
import { getApiUrl } from '../../core/config/api-config';

@Component({
  selector: 'app-video-gallery-page',
  standalone: true,
  imports: [CommonModule, RouterLink],
  template: `
<div class="gallery-wrap">
  <header class="gallery-head">
    <div>
      <h1>🎬 GENERATED VIDEOS GALLERY</h1>
      <p>Preview, inspect scripts & SEO, or delete generated reels in one place</p>
    </div>
    <div class="actions">
      <a routerLink="/blast/studio" class="btn-primary">+ Create New Video</a>
      <button class="btn-secondary" (click)="loadVideos()">↻ Refresh</button>
    </div>
  </header>

  @if (selectedVideo()) {
    <section class="player-modal">
      <div class="player-card">
        <div class="player-top">
          <h3>{{ selectedVideo().title }}</h3>
          <button class="btn-close" (click)="selectedVideo.set(null)">✕ Close</button>
        </div>
        <video [src]="fullUrl(selectedVideo().video_url)" controls autoplay class="video-el"></video>
        <div class="meta-bar">
          <span>Genre: <strong>{{ selectedVideo().genre }}</strong></span>
          <span>Lang: <strong>{{ selectedVideo().lang | uppercase }}</strong></span>
          <span>Style: <strong>{{ selectedVideo().style }}</strong></span>
          <span>Duration: <strong>{{ selectedVideo().duration_sec }}s</strong></span>
          <span>Size: <strong>{{ selectedVideo().size_mb }} MB</strong></span>
        </div>
        @if (selectedVideo().narration) {
          <p class="narration-box">{{ selectedVideo().narration }}</p>
        }
      </div>
    </section>
  }

  <div class="videos-grid">
    @for (v of videos(); track v.id) {
      <div class="video-card">
        <div class="thumb-wrap" (click)="selectedVideo.set(v)">
          @if (v.thumb_url) {
            <img [src]="fullUrl(v.thumb_url)" alt="Thumbnail" />
          } @else {
            <div class="thumb-placeholder">🎬</div>
          }
          <span class="play-badge">▶ Play ({{ v.duration_sec }}s)</span>
        </div>
        <div class="card-body">
          <div class="badges">
            <span class="badge">{{ v.genre }}</span>
            <span class="badge lang">{{ v.lang | uppercase }}</span>
            <span class="badge">{{ v.style }}</span>
          </div>
          <h4>{{ v.title }}</h4>
          <div class="card-footer">
            <span class="size">{{ v.size_mb }} MB</span>
            <div class="btn-row">
              <button class="btn-view" (click)="selectedVideo.set(v)">👁 View</button>
              <button class="btn-del" (click)="deleteVideo(v.id)">🗑 Delete</button>
            </div>
          </div>
        </div>
      </div>
    } @empty {
      <div class="empty-box">No generated videos yet. Go to YouTube Studio to create your first one!</div>
    }
  </div>
</div>
  `,
  styles: [`
    .gallery-wrap { padding: 0; color: var(--text-primary, #f8fafc); }
    .gallery-head { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px; margin-bottom: 20px; }
    .gallery-head h1 { margin: 0; font-size: 1.4rem; font-weight: 800; }
    .gallery-head p { margin: 4px 0 0; color: var(--text-muted, #94a3b8); font-size: 0.85rem; }
    .actions { display: flex; gap: 10px; }
    .btn-primary { background: linear-gradient(135deg, #ef4444, #f59e0b); color: #fff; padding: 10px 16px; border-radius: 10px; text-decoration: none; font-weight: 700; }
    .btn-secondary { background: rgba(255,255,255,0.06); border: 1px solid var(--border-subtle, rgba(255,255,255,0.16)); color: var(--text-primary, #f8fafc); padding: 10px 16px; border-radius: 10px; cursor: pointer; }
    .videos-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 18px; }
    .video-card { background: var(--surface-raised, rgba(16, 24, 38, 0.86)); border: 1px solid var(--border-subtle, rgba(255,255,255,0.1)); border-radius: 16px; overflow: hidden; display: flex; flex-direction: column; box-shadow: var(--abhi-raised-shadow, 0 8px 24px rgba(0,0,0,0.28)); }
    .thumb-wrap { position: relative; height: 220px; background: #020617; cursor: pointer; display: flex; align-items: center; justify-content: center; overflow: hidden; }
    .thumb-wrap img { width: 100%; height: 100%; object-fit: cover; }
    .thumb-placeholder { font-size: 3rem; }
    .play-badge { position: absolute; bottom: 10px; right: 10px; background: rgba(0,0,0,0.75); color: #fbbf24; padding: 4px 10px; border-radius: 8px; font-size: 0.78rem; font-weight: 700; }
    .card-body { padding: 14px; display: flex; flex-direction: column; gap: 10px; flex: 1; }
    .badges { display: flex; gap: 6px; flex-wrap: wrap; }
    .badge { font-size: 0.68rem; padding: 2px 8px; border-radius: 12px; background: rgba(56, 189, 248, 0.15); color: #38bdf8; text-transform: uppercase; font-weight: 700; }
    .badge.lang { background: rgba(245, 158, 11, 0.18); color: #fbbf24; }
    .card-body h4 { margin: 0; font-size: 0.95rem; line-height: 1.3; }
    .card-footer { margin-top: auto; display: flex; justify-content: space-between; align-items: center; }
    .size { font-size: 0.75rem; color: #94a3b8; }
    .btn-row { display: flex; gap: 8px; }
    .btn-view { background: rgba(16, 185, 129, 0.16); color: #10b981; border: 1px solid rgba(16,185,129,0.3); padding: 5px 10px; border-radius: 6px; cursor: pointer; font-size: 0.78rem; }
    .btn-del { background: rgba(239, 68, 68, 0.16); color: #ef4444; border: 1px solid rgba(239,68,68,0.3); padding: 5px 10px; border-radius: 6px; cursor: pointer; font-size: 0.78rem; }
    .player-modal { position: fixed; inset: 0; background: rgba(2, 6, 23, 0.85); z-index: 999; display: flex; align-items: center; justify-content: center; padding: 24px; }
    .player-card { background: #0f172a; border: 1px solid rgba(255,255,255,0.2); border-radius: 16px; padding: 20px; max-width: 720px; width: 100%; }
    .player-top { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; }
    .player-top h3 { margin: 0; }
    .btn-close { background: rgba(239,68,68,0.2); color: #ef4444; border: none; padding: 6px 12px; border-radius: 8px; cursor: pointer; font-weight: 700; }
    .video-el { width: 100%; max-height: 60vh; border-radius: 10px; background: #000; }
    .meta-bar { display: flex; gap: 16px; flex-wrap: wrap; margin-top: 12px; font-size: 0.82rem; color: #cbd5e1; }
    .narration-box { margin-top: 10px; padding: 10px; background: rgba(255,255,255,0.04); border-radius: 8px; font-size: 0.82rem; color: #94a3b8; max-height: 110px; overflow-y: auto; }
    .empty-box { grid-column: 1 / -1; text-align: center; padding: 48px; color: #64748b; }
  `]
})
export class VideoGalleryPageComponent implements OnInit {
  videos = signal<any[]>([]);
  selectedVideo = signal<any>(null);

  constructor(private http: HttpClient) {}

  ngOnInit(): void {
    this.loadVideos();
  }

  fullUrl(path: string): string {
    return getApiUrl(path);
  }

  loadVideos(): void {
    this.http.get<any>(getApiUrl('/api/v1/youtube-studio/videos')).subscribe({
      next: (res) => this.videos.set(res.videos || []),
      error: () => {}
    });
  }

  deleteVideo(id: string): void {
    this.http.delete<any>(getApiUrl(`/api/v1/youtube-studio/videos/${id}`)).subscribe({
      next: () => {
        if (this.selectedVideo()?.id === id) this.selectedVideo.set(null);
        this.loadVideos();
      },
      error: () => {}
    });
  }
}
