import { Component, signal, effect } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ContentService } from '../services/content.service';

@Component({
  selector: 'ag-content-studio',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
<div class="cs-page">
  <div class="cs-header">
    <div>
      <h1 class="cs-title">🎬 Content Studio</h1>
      <p class="cs-sub">BLAST Channel · Real videos + AI-powered content generation</p>
    </div>
    <div class="cs-actions">
      <button class="btn-refresh" (click)="refresh()"><i class="fas fa-sync-alt"></i> Refresh</button>
      <button class="btn-gen" (click)="showScriptModal = true" [disabled]="!selectedTopic">
        <i class="fas fa-magic"></i> Generate Script
      </button>
    </div>
  </div>

  <!-- Tabs -->
  <div class="tabs">
    <button [class.active]="tab === 'videos'" (click)="tab='videos'">🎥 Real Videos ({{ contentSvc.videos().length }})</button>
    <button [class.active]="tab === 'topics'" (click)="tab='topics'">🔥 AI Trending ({{ contentSvc.topics().length }})</button>
    <button [class.active]="tab === 'script'" (click)="tab='script'" *ngIf="generatedScript">📝 Generated Script</button>
  </div>

  <!-- Videos Tab -->
  <div class="tab-content" *ngIf="tab === 'videos'">
    <div class="loading-msg" *ngIf="contentSvc.loading()">
      <i class="fas fa-spinner fa-spin"></i> Loading real videos from BLAST channel...
    </div>
    <div class="videos-grid" *ngIf="!contentSvc.loading()">
      <div class="vid-card" *ngFor="let v of contentSvc.videos()">
        <div class="vid-thumb" [style.backgroundImage]="v.thumbnail ? 'url(' + v.thumbnail + ')' : ''">
          <div class="vid-overlay">
            <a [href]="v.url" target="_blank" class="play-btn"><i class="fas fa-play"></i></a>
          </div>
          <div class="vid-no-thumb" *ngIf="!v.thumbnail"><i class="fas fa-video"></i></div>
        </div>
        <div class="vid-body">
          <p class="vid-title">{{ v.title }}</p>
          <div class="vid-stats">
            <span class="vs cyan"><i class="fas fa-eye"></i> {{ v.views | number }}</span>
            <span class="vs pink"><i class="fas fa-heart"></i> {{ v.likes | number }}</span>
            <span class="vs purple"><i class="fas fa-comment"></i> {{ v.comments | number }}</span>
          </div>
          <div class="vid-foot">
            <span class="vid-date">{{ v.publishedAt | date:'mediumDate' }}</span>
            <span class="vid-status" [class]="'vs-' + v.status">{{ v.status }}</span>
          </div>
        </div>
      </div>
      <div class="empty-state" *ngIf="!contentSvc.videos().length">
        <i class="fas fa-video"></i><br>No videos loaded. Backend must be running on port 8000.
      </div>
    </div>
  </div>

  <!-- Topics Tab -->
  <div class="tab-content" *ngIf="tab === 'topics'">
    <div class="loading-msg" *ngIf="contentSvc.loading()">
      <i class="fas fa-spinner fa-spin"></i> Fetching AI trending analysis from Gemini...
    </div>
    <div class="topics-grid" *ngIf="!contentSvc.loading()">
      <div class="topic-card" *ngFor="let t of contentSvc.topics(); let i = index"
           [class.selected]="selectedTopic?.title === t.title"
           (click)="selectTopic(t)">
        <div class="topic-head">
          <div class="topic-rank">{{ i+1 }}</div>
          <span class="topic-status-badge" [class]="'tb-' + t.status">{{ t.status }}</span>
          <div class="topic-score-ring" [style.color]="t.score > 90 ? '#ef4444' : t.score > 75 ? '#fbbf24' : '#00e5c3'">
            {{ t.score }}
          </div>
        </div>
        <h3 class="topic-title">{{ t.title }}</h3>
        <p class="topic-reason">{{ t.reason }}</p>
        <div class="topic-kws">
          <span class="kw" *ngFor="let k of t.keywords?.slice(0,3)">{{ k }}</span>
        </div>
        <div class="topic-meta" *ngIf="t.estimated_views">
          <i class="fas fa-chart-bar"></i> Est. {{ t.estimated_views }}
        </div>
        <button class="btn-use-topic" (click)="selectTopic(t); tab='script'; generateScript(t.title)">
          <i class="fas fa-magic"></i> Generate Script
        </button>
      </div>
      <div class="empty-state" *ngIf="!contentSvc.topics().length">
        <i class="fas fa-fire"></i><br>AI topic analysis loading... (Gemini API required)
      </div>
    </div>
  </div>

  <!-- Script Tab -->
  <div class="tab-content" *ngIf="tab === 'script' && generatedScript">
    <div class="script-panel">
      <div class="script-head">
        <div>
          <h2 class="script-title">{{ selectedTopic?.title }}</h2>
          <div class="script-meta">
            <span><i class="fas fa-file-word"></i> {{ generatedScript.word_count | number }} words</span>
            <span><i class="fas fa-clock"></i> ~{{ generatedScript.estimated_duration_mins }} min</span>
          </div>
        </div>
        <button class="btn-copy" (click)="copyScript()"><i class="fas fa-copy"></i> Copy</button>
      </div>
      <pre class="script-body">{{ generatedScript.script }}</pre>
    </div>
  </div>

  <div class="tab-content" *ngIf="tab === 'script' && generatingScript">
    <div class="generating">
      <div class="gen-spinner"></div>
      <p>Krishna AI is generating your script with Gemini 1.5 Pro...</p>
      <p class="gen-sub">This takes 30-60 seconds for a 12-minute video script.</p>
    </div>
  </div>
</div>
`,
  styles: [`
.cs-page { padding:0; }
.cs-header { display:flex; align-items:flex-start; justify-content:space-between; margin-bottom:22px; flex-wrap:wrap; gap:14px; }
.cs-title { font-family:var(--ag-font-display); font-size:2rem; font-weight:900; background:linear-gradient(135deg,#ec4899,#f97316,#fbbf24); -webkit-background-clip:text; -webkit-text-fill-color:transparent; background-clip:text; }
.cs-sub { color:var(--ag-text-muted); font-size:.85rem; margin-top:4px; }
.cs-actions { display:flex; gap:10px; }
.btn-refresh { background:rgba(255,255,255,.06); color:var(--ag-text-secondary); border:1px solid rgba(255,255,255,.1); padding:10px 18px; border-radius:10px; font-weight:600; cursor:pointer; display:flex; align-items:center; gap:8px; transition:all .2s; }
.btn-refresh:hover { background:rgba(255,255,255,.1); color:var(--ag-text-primary); }
.btn-gen { background:linear-gradient(135deg,#ec4899,#f97316); color:#fff; border:none; padding:10px 20px; border-radius:10px; font-weight:700; cursor:pointer; display:flex; align-items:center; gap:8px; transition:all .2s; }
.btn-gen:hover { transform:translateY(-2px); box-shadow:0 0 25px rgba(236,72,153,.4); }
.btn-gen:disabled { opacity:.5; cursor:not-allowed; transform:none; }

/* Tabs */
.tabs { display:flex; gap:4px; margin-bottom:22px; background:rgba(255,255,255,.03); border:1px solid rgba(255,255,255,.07); border-radius:12px; padding:4px; }
.tabs button { flex:1; padding:10px 16px; background:transparent; border:none; color:var(--ag-text-muted); font-weight:600; font-size:.85rem; border-radius:9px; cursor:pointer; transition:all .2s; }
.tabs button.active { background:linear-gradient(135deg,rgba(236,72,153,.2),rgba(249,115,22,.15)); color:var(--ag-text-primary); border:1px solid rgba(236,72,153,.25); }
.tabs button:hover:not(.active) { color:var(--ag-text-primary); background:rgba(255,255,255,.04); }

/* Tab Content */
.tab-content { min-height:400px; }
.loading-msg { text-align:center; color:var(--ag-text-muted); padding:60px; font-size:.9rem; i { margin-right:8px; } }

/* Videos Grid */
.videos-grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(260px,1fr)); gap:16px; }
.vid-card { background:rgba(15,15,35,.7); border:1px solid rgba(255,255,255,.07); border-radius:14px; overflow:hidden; transition:all .3s; }
.vid-card:hover { transform:translateY(-4px); border-color:rgba(236,72,153,.25); box-shadow:0 8px 32px rgba(236,72,153,.1); }
.vid-thumb { width:100%; height:160px; background:linear-gradient(135deg,rgba(236,72,153,.15),rgba(124,58,237,.1)); position:relative; background-size:cover; background-position:center; display:flex; align-items:center; justify-content:center; }
.vid-overlay { position:absolute; inset:0; background:rgba(0,0,0,.4); display:flex; align-items:center; justify-content:center; opacity:0; transition:opacity .2s; }
.vid-card:hover .vid-overlay { opacity:1; }
.play-btn { width:48px; height:48px; background:rgba(236,72,153,.9); border-radius:50%; display:flex; align-items:center; justify-content:center; color:#fff; font-size:1rem; text-decoration:none; transition:transform .2s; }
.play-btn:hover { transform:scale(1.1); }
.vid-no-thumb { color:rgba(236,72,153,.4); font-size:2rem; }
.vid-body { padding:14px; }
.vid-title { font-size:.85rem; font-weight:600; line-height:1.4; margin-bottom:10px; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden; }
.vid-stats { display:flex; gap:10px; margin-bottom:8px; }
.vs { font-size:.72rem; display:flex; align-items:center; gap:4px; font-weight:600; }
.vs.cyan { color:#00e5c3; } .vs.pink { color:#ec4899; } .vs.purple { color:#7c3aed; }
.vid-foot { display:flex; align-items:center; justify-content:space-between; }
.vid-date { font-size:.7rem; color:var(--ag-text-muted); }
.vid-status { font-size:.68rem; font-weight:700; padding:2px 8px; border-radius:20px; }
.vs-published { background:rgba(16,185,129,.15); color:#10b981; }
.vs-processing { background:rgba(59,130,246,.15); color:#3b82f6; }

/* Topics Grid */
.topics-grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(280px,1fr)); gap:16px; }
.topic-card { background:rgba(15,15,35,.7); border:1px solid rgba(255,255,255,.07); border-radius:14px; padding:18px; cursor:pointer; transition:all .3s; }
.topic-card:hover { border-color:rgba(251,191,36,.3); box-shadow:0 4px 24px rgba(251,191,36,.08); transform:translateY(-3px); }
.topic-card.selected { border-color:rgba(236,72,153,.4); background:rgba(236,72,153,.05); }
.topic-head { display:flex; align-items:center; gap:8px; margin-bottom:12px; }
.topic-rank { width:28px; height:28px; border-radius:50%; background:rgba(255,255,255,.06); display:flex; align-items:center; justify-content:center; font-size:.75rem; font-weight:700; flex-shrink:0; }
.topic-status-badge { font-size:.65rem; font-weight:700; padding:2px 8px; border-radius:20px; }
.tb-hot { background:rgba(239,68,68,.15); color:#ef4444; }
.tb-trending { background:rgba(251,191,36,.15); color:#fbbf24; }
.tb-new { background:rgba(16,185,129,.15); color:#10b981; }
.topic-score-ring { font-family:var(--ag-font-display); font-size:1.4rem; font-weight:900; margin-left:auto; }
.topic-title { font-size:.9rem; font-weight:700; margin-bottom:6px; line-height:1.4; }
.topic-reason { font-size:.75rem; color:var(--ag-text-muted); margin-bottom:10px; line-height:1.5; }
.topic-kws { display:flex; gap:5px; flex-wrap:wrap; margin-bottom:8px; }
.kw { font-size:.65rem; padding:2px 8px; border-radius:20px; background:rgba(0,229,195,.1); color:#00e5c3; border:1px solid rgba(0,229,195,.15); }
.topic-meta { font-size:.72rem; color:var(--ag-text-muted); margin-bottom:12px; i { margin-right:4px; } }
.btn-use-topic { width:100%; background:linear-gradient(135deg,rgba(236,72,153,.15),rgba(249,115,22,.1)); color:#ec4899; border:1px solid rgba(236,72,153,.2); padding:8px 14px; border-radius:8px; font-size:.78rem; font-weight:600; cursor:pointer; display:flex; align-items:center; justify-content:center; gap:6px; transition:all .2s; margin-top:4px; }
.btn-use-topic:hover { background:linear-gradient(135deg,rgba(236,72,153,.25),rgba(249,115,22,.2)); }

/* Script */
.script-panel { background:rgba(15,15,35,.7); border:1px solid rgba(0,229,195,.15); border-radius:14px; padding:24px; }
.script-head { display:flex; align-items:flex-start; justify-content:space-between; margin-bottom:18px; }
.script-title { font-family:var(--ag-font-display); font-size:1.3rem; font-weight:800; color:#00e5c3; }
.script-meta { display:flex; gap:14px; margin-top:6px; span { font-size:.75rem; color:var(--ag-text-muted); display:flex; align-items:center; gap:5px; } }
.btn-copy { background:rgba(0,229,195,.1); color:#00e5c3; border:1px solid rgba(0,229,195,.2); padding:8px 16px; border-radius:8px; font-weight:600; cursor:pointer; display:flex; align-items:center; gap:6px; font-size:.82rem; transition:all .2s; }
.btn-copy:hover { background:rgba(0,229,195,.2); }
.script-body { background:rgba(0,0,0,.3); border:1px solid rgba(255,255,255,.06); border-radius:10px; padding:20px; font-family:var(--ag-font-mono); font-size:.8rem; line-height:1.8; color:var(--ag-text-secondary); white-space:pre-wrap; max-height:500px; overflow-y:auto; }

.generating { display:flex; flex-direction:column; align-items:center; justify-content:center; gap:16px; padding:80px; color:var(--ag-text-muted); }
.gen-spinner { width:48px; height:48px; border:3px solid rgba(255,255,255,.1); border-top-color:#ec4899; border-radius:50%; animation:ag-spin 1s linear infinite; }
.gen-sub { font-size:.78rem; }

.empty-state { text-align:center; color:var(--ag-text-muted); padding:60px; font-size:.9rem; grid-column:1/-1; i { font-size:2rem; margin-bottom:12px; display:block; color:rgba(255,255,255,.1); } }

@media(max-width:768px) { .videos-grid,.topics-grid { grid-template-columns:1fr; } }
  `]
})
export class ContentStudioComponent {
  tab = 'videos';
  selectedTopic: any = null;
  generatedScript: any = null;
  generatingScript = false;
  showScriptModal = false;

  constructor(public contentSvc: ContentService) {}

  selectTopic(t: any): void {
    this.selectedTopic = t;
  }

  refresh(): void {
    this.contentSvc.loadRealData(true);
  }

  generateScript(topic: string): void {
    this.generatingScript = true;
    this.generatedScript = null;
    this.tab = 'script';
    this.contentSvc.generateScript(topic, 12).subscribe({
      next: (res) => {
        if (res.success && res.data) {
          this.generatedScript = res.data;
        }
        this.generatingScript = false;
      },
      error: () => { this.generatingScript = false; }
    });
  }

  copyScript(): void {
    if (this.generatedScript?.script) {
      navigator.clipboard.writeText(this.generatedScript.script);
    }
  }
}
