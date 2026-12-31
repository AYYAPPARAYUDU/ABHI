import { Injectable, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { environment } from '../../../../environments/environment';

@Injectable({ providedIn: 'root' })
export class ContentService {
  topics = signal<any[]>([]);
  videos = signal<any[]>([]);
  loading = signal<boolean>(false);
  error = signal<string>('');

  private apiUrl = environment.apiUrl;
  private lastLoadedAt = 0;

  constructor(private http: HttpClient) {
    this.loadRealData();
  }

  loadRealData(force: boolean = false): void {
    const now = Date.now();
    if (!force && this.videos().length > 0 && (now - this.lastLoadedAt) < 60000) {
      return;
    }
    this.lastLoadedAt = now;
    this.loading.set(true);
    this.loadVideos();
    this.loadTopics();
  }

  loadVideos(): void {
    this.http.get<any>(`${this.apiUrl}/content/videos`).subscribe({
      next: (res) => {
        if (res.success && res.data) {
          this.videos.set(res.data.map((v: any) => ({
            id: v.id,
            title: v.title,
            description: v.description || '',
            thumbnail: v.thumbnail || '',
            publishedAt: v.publishedAt || '',
            views: v.views || 0,
            likes: v.likes || 0,
            comments: v.comments || 0,
            status: v.status || 'published',
            url: v.url || `https://youtube.com/watch?v=${v.id}`
          })));
        }
        this.loading.set(false);
      },
      error: (err) => {
        this.error.set('Could not load videos from YouTube');
        this.loading.set(false);
      }
    });
  }

  loadTopics(): void {
    this.http.get<any>(`${this.apiUrl}/content/topics`).subscribe({
      next: (res) => {
        if (res.success && res.data) {
          this.topics.set(res.data);
        }
      },
      error: () => this.error.set('Could not load trending topics')
    });
  }

  generateScript(topic: string, duration: number = 12) {
    return this.http.post<any>(`${this.apiUrl}/content/generate-script`, {
      topic, duration_mins: duration
    });
  }

  optimizeSEO(title: string) {
    return this.http.post<any>(`${this.apiUrl}/content/optimize-seo`, { title });
  }
}
