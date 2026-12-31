import { Component, effect } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { PipelineService } from '../services/pipeline.service';
import { ContentService } from '../services/content.service';

@Component({
  selector: 'ag-automation',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
<div class="auto-page">
  <div class="auto-header">
    <div>
      <h1 class="auto-title">🤖 Automation Pipeline</h1>
      <p class="auto-sub">Krishna AI · BLAST Channel Automation</p>
    </div>
    <div class="auto-actions">
      <div class="auto-controls">
        <input class="topic-input" [(ngModel)]="topicInput" placeholder="Enter topic (optional — AI picks best)">
        <label class="auto-check">
          <input type="checkbox" [(ngModel)]="autoUpload"> Auto Upload
        </label>
        <label class="auto-check">
          <input type="checkbox" [(ngModel)]="shortsMode"> 9:16 Shorts
        </label>
        <select class="topic-input" style="width:110px;" [(ngModel)]="selectedLang">
          <option value="en">English</option>
          <option value="te">Telugu</option>
          <option value="hi">Hindi</option>
        </select>
        <select class="topic-input" style="width:140px;" [(ngModel)]="selectedStyle">
          <option value="motion">Motion UI</option>
          <option value="story">AI Story</option>
          <option value="blender">Blender 3D</option>
        </select>
      </div>
      <button class="btn-run" (click)="run3D()" [disabled]="pipelineSvc.loading()" title="Merged ABHI + Blender 3D + YouTube">
        <i class="fas fa-cube"></i> {{ pipelineSvc.loading() ? 'Rendering...' : 'Run ABHI 3D Studio' }}
      </button>
      <a class="btn-reset" href="http://localhost:4200" target="_blank" style="text-decoration:none" title="Switch to ABHI Neural OS">
        <i class="fas fa-brain"></i> Open ABHI OS
      </a>
      <button class="btn-run" (click)="run()" [disabled]="pipelineSvc.loading()">
        <i class="fas fa-bolt"></i> {{ pipelineSvc.loading() ? 'Running...' : 'Run Pipeline' }}
      </button>
      <button class="btn-reset" (click)="reset()"><i class="fas fa-redo"></i> Reset</button>
    </div>
  </div>

  <!-- Status Banner -->
  <div class="status-banner" [class]="'sb-' + (pipelineSvc.pipelineStatus().status || 'idle')">
    <i class="fas" [ngClass]="{'fa-check-circle': pipelineSvc.pipelineStatus().status==='completed','fa-bolt fa-spin': pipelineSvc.pipelineStatus().status==='running','fa-pause-circle': pipelineSvc.pipelineStatus().status==='idle','fa-times-circle': pipelineSvc.pipelineStatus().status==='failed'}"></i>
    <span>Status: <strong>{{ pipelineSvc.pipelineStatus().status | titlecase }}</strong></span>
    <span *ngIf="pipelineSvc.pipelineStatus().currentTopic">— Topic: <em>{{ pipelineSvc.pipelineStatus().currentTopic }}</em></span>
    <span *ngIf="pipelineSvc.pipelineStatus().lastRun" class="last-run">Last run: {{ pipelineSvc.pipelineStatus().lastRun | date:'short' }}</span>
    <div class="progress-wrap" *ngIf="pipelineSvc.pipelineStatus().progress > 0">
      <div class="progress-fill" [style.width.%]="pipelineSvc.pipelineStatus().progress"></div>
      <span class="progress-pct">{{ pipelineSvc.pipelineStatus().progress }}%</span>
    </div>
  </div>

  <div class="auto-grid">
    <!-- Steps -->
    <div class="card">
      <div class="card-hd">⚙️ Pipeline Steps</div>
      <div class="steps">
        <div class="step" *ngFor="let s of pipelineSvc.pipelineStatus().steps; let i = index">
          <div class="step-num" [class]="'sn-' + s.status">{{ i + 1 }}</div>
          <div class="step-body">
            <span class="step-name">{{ s.name }}</span>
            <span class="step-msg">{{ s.message }}</span>
          </div>
          <div class="step-badge" [class]="'st-' + s.status">
            <i class="fas" [ngClass]="{'fa-check': s.status==='completed','fa-spinner fa-spin': s.status==='running','fa-clock': s.status==='pending','fa-times': s.status==='failed'}"></i>
            {{ s.status }}
          </div>
        </div>
        <div class="empty-steps" *ngIf="!pipelineSvc.pipelineStatus().steps?.length">
          <i class="fas fa-robot"></i> Click "Run Pipeline" — Krishna AI will start automatically
        </div>
      </div>
    </div>

    <!-- Trending Topics for quick run -->
    <div class="card">
      <div class="card-hd">🔥 Trending Topics — Click to Use</div>
      <div class="topics">
        <div class="topic-btn" *ngFor="let t of topics" (click)="useTopicAndRun(t.title)">
          <div class="topic-score" [style.color]="t.score > 90 ? '#ef4444' : t.score > 75 ? '#fbbf24' : '#00e5c3'">{{ t.score }}</div>
          <div class="topic-info">
            <span class="topic-title">{{ t.title }}</span>
            <span class="topic-reason">{{ t.reason }}</span>
          </div>
          <span class="topic-st" [class]="'ts-' + t.status">{{ t.status }}</span>
        </div>
        <div class="empty-steps" *ngIf="!topics.length"><i class="fas fa-sync fa-spin"></i> Loading AI topics...</div>
      </div>
    </div>

    <!-- Live Monitor Room -->
    <div class="card" style="grid-column: 1 / -1; border-color: rgba(0,229,195,.25);">
      <div class="card-hd" style="display:flex; justify-content:space-between; align-items:center;">
        <span>🎥 Live Monitor Room — ABHI 3D Creation & GPU Telemetry</span>
        <button class="btn-reset" (click)="refreshMonitor()" style="padding:4px 10px; font-size:.75rem;">
          <i class="fas fa-sync"></i> Refresh Live
        </button>
      </div>
      <div style="display:grid; grid-template-columns: 220px 1fr 1fr; gap:16px; align-items:start;">
        <div style="background:#0b1120; border:1px solid rgba(255,255,255,.1); border-radius:10px; min-height:180px; display:flex; align-items:center; justify-content:center; overflow:hidden;">
          <img *ngIf="pipelineSvc.previewUrl()" [src]="pipelineSvc.previewUrl()" alt="Live Blender Frame" style="max-width:100%; max-height:240px; object-fit:contain;">
          <span *ngIf="!pipelineSvc.previewUrl()" style="font-size:.75rem; color:#64748b; text-align:center; padding:12px;">Live Blender frame preview appears here during render</span>
        </div>
        <div class="mcp-info">
          <div class="mcp-row"><span class="mcp-key">Stage</span><span class="mcp-val cyan">{{ pipelineSvc.monitorData().monitor.stage }}</span></div>
          <div class="mcp-row"><span class="mcp-key">Blender Frame</span><span class="mcp-val">{{ pipelineSvc.monitorData().monitor.current_frame }} / {{ pipelineSvc.monitorData().monitor.total_frames }} ({{ pipelineSvc.monitorData().monitor.render_pct }}%)</span></div>
          <div class="mcp-row"><span class="mcp-key">ETA</span><span class="mcp-val gold">{{ pipelineSvc.monitorData().monitor.eta_sec || 0 }}s</span></div>
          <div class="mcp-row"><span class="mcp-key">GPU</span><span class="mcp-val purple">{{ pipelineSvc.monitorData().gpu.name }} · {{ pipelineSvc.monitorData().gpu.util_pct }}% · {{ pipelineSvc.monitorData().gpu.temp_c }}°C</span></div>
          <div class="mcp-row"><span class="mcp-key">VRAM</span><span class="mcp-val">{{ pipelineSvc.monitorData().gpu.vram_used_mb }} / {{ pipelineSvc.monitorData().gpu.vram_total_mb }} MB</span></div>
        </div>
        <div class="mcp-info">
          <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:6px;">
            <span class="mcp-key">🌐 Online YouTube / IG References</span>
            <button class="btn-reset" (click)="fetchRefs()" style="padding:3px 8px; font-size:.7rem;">Scan Online</button>
          </div>
          <div *ngFor="let r of pipelineSvc.onlineRefs().youtube_references | slice:0:4" class="mcp-row" style="font-size:.75rem;">
            <span style="overflow:hidden; text-overflow:ellipsis; white-space:nowrap; max-width:75%;">{{ $any(r).title }}</span>
            <span class="mcp-val cyan">{{ $any(r).views | number }}</span>
          </div>
          <div *ngIf="!pipelineSvc.onlineRefs().youtube_references?.length" style="font-size:.75rem; color:#64748b;">
            Click "Scan Online" to pull viral YouTube & Google Trends references.
          </div>
        </div>
      </div>
    </div>

    <!-- Notification Status -->
    <div class="card notif-card">
      <div class="card-hd">🔔 Notification System</div>
      <div class="notif-info">
        <div class="notif-row">
          <i class="fas fa-envelope" style="color:#00e5c3"></i>
          <div>
            <span class="notif-label">Email Alert</span>
            <span class="notif-val">ayyapparayudu.ravuvari&#64;gmail.com</span>
          </div>
          <span class="notif-badge nb-active">Active</span>
        </div>
        <div class="notif-row">
          <i class="fas fa-sms" style="color:#7c3aed"></i>
          <div>
            <span class="notif-label">SMS Alert (Fast2SMS)</span>
            <span class="notif-val">+91 9390598938</span>
          </div>
          <span class="notif-badge nb-config">Configure API Key</span>
        </div>
        <p class="notif-hint">Notifications sent automatically when pipeline completes</p>
      </div>
    </div>

    <!-- MCP Server Status -->
    <div class="card mcp-card">
      <div class="card-hd">🔌 MCP Server</div>
      <div class="mcp-info">
        <div class="mcp-row"><span class="mcp-key">Endpoint</span><span class="mcp-val">http://localhost:8001</span></div>
        <div class="mcp-row"><span class="mcp-key">Tools</span><span class="mcp-val cyan">9 Active</span></div>
        <div class="mcp-row"><span class="mcp-key">Agent</span><span class="mcp-val purple">Krishna AI</span></div>
        <div class="mcp-row"><span class="mcp-key">LLM</span><span class="mcp-val gold">Gemini 1.5 Pro</span></div>
        <a href="http://localhost:8001/mcp/tools" target="_blank" class="mcp-link"><i class="fas fa-external-link-alt"></i> View MCP Tools</a>
      </div>
    </div>
  </div>
</div>
`,
  styles: [`
.auto-page { padding:0; }
.auto-header { display:flex; align-items:flex-start; justify-content:space-between; margin-bottom:24px; gap:16px; flex-wrap:wrap; }
.auto-title { font-family:var(--ag-font-display); font-size:2rem; font-weight:900; background:linear-gradient(135deg,#7c3aed,#ec4899,#f97316); -webkit-background-clip:text; -webkit-text-fill-color:transparent; background-clip:text; }
.auto-sub { color:var(--ag-text-muted); font-size:.85rem; margin-top:4px; }
.auto-actions { display:flex; align-items:center; gap:16px; flex-wrap:wrap; }
.auto-controls { display:flex; align-items:center; gap:12px; }
.auto-check { display:flex; align-items:center; gap:6px; font-size:.85rem; font-weight:600; color:var(--ag-text-muted); cursor:pointer; }
.auto-check input { width:16px; height:16px; accent-color:#7c3aed; }
.topic-input { background:rgba(255,255,255,.05); border:1px solid rgba(255,255,255,.1); border-radius:10px; color:var(--ag-text-primary); padding:10px 16px; font-size:.88rem; width:260px; outline:none; transition:all .2s; }
.topic-input:focus { border-color:rgba(124,58,237,.4); box-shadow:0 0 0 3px rgba(124,58,237,.15); }
.btn-run { background:linear-gradient(135deg,#7c3aed,#ec4899); color:#fff; border:none; padding:10px 22px; border-radius:10px; font-weight:700; cursor:pointer; display:flex; align-items:center; gap:8px; transition:all .2s; }
.btn-run:hover { transform:translateY(-2px); box-shadow:0 0 25px rgba(124,58,237,.5); }
.btn-run:disabled { opacity:.6; cursor:not-allowed; transform:none; }
.btn-reset { background:rgba(255,255,255,.06); color:var(--ag-text-muted); border:1px solid rgba(255,255,255,.1); padding:10px 18px; border-radius:10px; font-weight:600; cursor:pointer; transition:all .2s; }
.btn-reset:hover { color:var(--ag-text-primary); background:rgba(255,255,255,.1); }

/* Status Banner */
.status-banner { display:flex; align-items:center; gap:12px; padding:14px 22px; border-radius:12px; margin-bottom:22px; flex-wrap:wrap; }
.sb-idle { background:rgba(107,107,128,.1); border:1px solid rgba(107,107,128,.2); color:#9ca3af; }
.sb-running { background:rgba(59,130,246,.1); border:1px solid rgba(59,130,246,.25); color:#3b82f6; animation:ag-rainbow-border 3s linear infinite; }
.sb-completed { background:rgba(16,185,129,.1); border:1px solid rgba(16,185,129,.25); color:#10b981; }
.sb-failed { background:rgba(239,68,68,.1); border:1px solid rgba(239,68,68,.25); color:#ef4444; }
.last-run { margin-left:auto; font-size:.75rem; color:var(--ag-text-muted); }
.progress-wrap { width:100%; height:4px; background:rgba(255,255,255,.06); border-radius:4px; position:relative; display:flex; align-items:center; gap:8px; margin-top:6px; }
.progress-fill { height:100%; background:linear-gradient(90deg,#7c3aed,#ec4899,#f97316); border-radius:4px; transition:width .5s ease; }
.progress-pct { font-size:.72rem; font-weight:700; color:#ec4899; }

/* Grid */
.auto-grid { display:grid; grid-template-columns:1fr 1fr; gap:18px; }
.card { background:rgba(15,15,35,.7); border:1px solid rgba(255,255,255,.07); border-radius:14px; padding:20px; backdrop-filter:blur(16px); }
.card-hd { font-weight:700; margin-bottom:16px; font-size:.95rem; }

/* Steps */
.steps { display:flex; flex-direction:column; gap:8px; max-height:320px; overflow-y:auto; }
.step { display:flex; align-items:center; gap:12px; padding:10px; border-radius:10px; background:rgba(255,255,255,.02); border:1px solid rgba(255,255,255,.04); transition:all .2s; }
.step-num { width:30px; height:30px; border-radius:50%; display:flex; align-items:center; justify-content:center; font-size:.8rem; font-weight:700; flex-shrink:0; }
.sn-completed { background:rgba(16,185,129,.2); color:#10b981; }
.sn-running { background:rgba(59,130,246,.2); color:#3b82f6; }
.sn-pending { background:rgba(107,107,128,.1); color:#6b7280; }
.sn-failed { background:rgba(239,68,68,.2); color:#ef4444; }
.step-body { flex:1; min-width:0; }
.step-name { display:block; font-size:.83rem; font-weight:600; }
.step-msg { display:block; font-size:.72rem; color:var(--ag-text-muted); margin-top:2px; }
.step-badge { display:flex; align-items:center; gap:4px; font-size:.68rem; font-weight:700; padding:3px 10px; border-radius:20px; flex-shrink:0; text-transform:capitalize; }
.st-completed { background:rgba(16,185,129,.15); color:#10b981; }
.st-running { background:rgba(59,130,246,.15); color:#3b82f6; }
.st-pending { background:rgba(107,107,128,.1); color:#6b7280; }
.st-failed { background:rgba(239,68,68,.15); color:#ef4444; }
.empty-steps { text-align:center; color:var(--ag-text-muted); padding:30px; font-size:.85rem; i { margin-right:6px; } }

/* Topics */
.topics { display:flex; flex-direction:column; gap:8px; max-height:320px; overflow-y:auto; }
.topic-btn { display:flex; align-items:center; gap:10px; padding:10px 14px; border-radius:10px; background:rgba(255,255,255,.02); border:1px solid rgba(255,255,255,.05); cursor:pointer; transition:all .2s; }
.topic-btn:hover { background:rgba(124,58,237,.08); border-color:rgba(124,58,237,.25); transform:translateX(4px); }
.topic-score { font-family:var(--ag-font-display); font-size:1.1rem; font-weight:900; width:36px; text-align:center; flex-shrink:0; }
.topic-info { flex:1; min-width:0; }
.topic-title { display:block; font-size:.82rem; font-weight:600; }
.topic-reason { display:block; font-size:.7rem; color:var(--ag-text-muted); margin-top:2px; }
.topic-st { font-size:.68rem; font-weight:700; padding:3px 10px; border-radius:20px; flex-shrink:0; }
.ts-hot { background:rgba(239,68,68,.15); color:#ef4444; }
.ts-trending { background:rgba(251,191,36,.15); color:#fbbf24; }
.ts-new { background:rgba(16,185,129,.15); color:#10b981; }

/* Notification */
.notif-card { border-color:rgba(0,229,195,.12); }
.notif-info { display:flex; flex-direction:column; gap:12px; }
.notif-row { display:flex; align-items:center; gap:14px; padding:12px; border-radius:10px; background:rgba(255,255,255,.02); border:1px solid rgba(255,255,255,.05); }
.notif-label { display:block; font-size:.72rem; color:var(--ag-text-muted); text-transform:uppercase; letter-spacing:.4px; }
.notif-val { display:block; font-size:.82rem; font-weight:600; margin-top:2px; }
.notif-badge { font-size:.68rem; font-weight:700; padding:3px 10px; border-radius:20px; margin-left:auto; flex-shrink:0; }
.nb-active { background:rgba(16,185,129,.15); color:#10b981; }
.nb-config { background:rgba(251,191,36,.15); color:#fbbf24; }
.notif-hint { font-size:.75rem; color:var(--ag-text-muted); font-style:italic; }

/* MCP */
.mcp-card { border-color:rgba(124,58,237,.15); }
.mcp-info { display:flex; flex-direction:column; gap:10px; }
.mcp-row { display:flex; align-items:center; justify-content:space-between; padding:8px 12px; border-radius:8px; background:rgba(255,255,255,.02); }
.mcp-key { font-size:.75rem; color:var(--ag-text-muted); text-transform:uppercase; letter-spacing:.3px; }
.mcp-val { font-size:.82rem; font-weight:600; }
.mcp-val.cyan { color:#00e5c3; } .mcp-val.purple { color:#7c3aed; } .mcp-val.gold { color:#fbbf24; }
.mcp-link { display:flex; align-items:center; gap:8px; color:#7c3aed; font-size:.82rem; font-weight:600; text-decoration:none; margin-top:4px; transition:color .2s; }
.mcp-link:hover { color:#ec4899; }

@media(max-width:1024px) { .auto-grid { grid-template-columns:1fr; } }
  `]
})
export class AutomationComponent {
  topicInput = '';
  autoUpload = true; // Enabled by default as requested
  shortsMode = true;
  selectedLang = 'en';
  selectedStyle = 'motion';
  topics: any[] = [];

  constructor(public pipelineSvc: PipelineService, private contentSvc: ContentService) {
    effect(() => { this.topics = this.contentSvc.topics(); });
  }

  run3D(): void {
    this.pipelineSvc.run3DStudioPipeline(this.topicInput || undefined, this.autoUpload, this.shortsMode, this.selectedLang, this.selectedStyle);
    this.topicInput = '';
  }

  run(): void {
    this.pipelineSvc.runPipeline(this.topicInput || undefined, this.autoUpload);
    this.topicInput = '';
  }

  refreshMonitor(): void {
    this.pipelineSvc.loadMonitor();
  }

  fetchRefs(): void {
    this.pipelineSvc.loadOnlineReferences(this.topicInput || 'AI agents future tech');
  }

  reset(): void {
    this.pipelineSvc.resetPipeline();
  }

  useTopicAndRun(title: string): void {
    this.pipelineSvc.runPipeline(title);
  }
}
