import { Component, OnInit, OnDestroy, effect } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { DrivePipelineService } from '../services/drive-pipeline.service';

@Component({
  selector: 'ag-drive-videos',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
<div class="dv-page">
  <!-- ═══════ HEADER ═══════ -->
  <div class="dv-header">
    <div class="dv-header-left">
      <h1 class="dv-title">
        <span class="dv-title-icon">📁</span>
        Drive Videos Pipeline
      </h1>
      <p class="dv-subtitle">Google Drive → YouTube · Automated Daily Upload</p>
    </div>
    <div class="dv-header-actions">
      <div class="dv-status-pill" [class]="'sp-' + svc.pipelineStatus().status">
        <span class="sp-dot"></span>
        {{ svc.pipelineStatus().status | titlecase }}
      </div>
      <button class="btn-generate" (click)="svc.generateQueue()" [disabled]="svc.loading()">
        <i class="fas fa-calendar-plus"></i> Generate Queue
      </button>
      <button class="btn-run" (click)="svc.runPipeline()" [disabled]="svc.loading() || svc.pipelineStatus().status === 'running'">
        <i class="fas fa-rocket"></i> {{ svc.pipelineStatus().status === 'running' ? 'Running...' : 'Run Pipeline' }}
      </button>
      <button class="btn-reset" (click)="svc.resetPipeline()">
        <i class="fas fa-redo"></i>
      </button>
    </div>
  </div>

  <!-- ═══════ PROGRESS BANNER ═══════ -->
  <div class="dv-progress-banner" *ngIf="svc.pipelineStatus().progress > 0">
    <div class="dv-progress-bar">
      <div class="dv-progress-fill" [style.width.%]="svc.pipelineStatus().progress"></div>
    </div>
    <div class="dv-progress-info">
      <span class="dv-progress-pct">{{ svc.pipelineStatus().progress }}%</span>
      <span class="dv-progress-msg">{{ svc.pipelineStatus().message || 'Processing...' }}</span>
    </div>
  </div>

  <!-- ═══════ STATS ROW ═══════ -->
  <div class="dv-stats-row">
    <div class="dv-stat-card">
      <div class="dv-stat-icon" style="--sc:#10b981"><i class="fas fa-cloud-arrow-up"></i></div>
      <div class="dv-stat-info">
        <span class="dv-stat-val">{{ svc.stats().total_uploaded || 0 }}</span>
        <span class="dv-stat-label">Total Uploaded</span>
      </div>
    </div>
    <div class="dv-stat-card">
      <div class="dv-stat-icon" style="--sc:#3b82f6"><i class="fas fa-percentage"></i></div>
      <div class="dv-stat-info">
        <span class="dv-stat-val">{{ svc.stats().success_rate || 0 }}%</span>
        <span class="dv-stat-label">Success Rate</span>
      </div>
    </div>
    <div class="dv-stat-card">
      <div class="dv-stat-icon" style="--sc:#f43f5e"><i class="fas fa-film"></i></div>
      <div class="dv-stat-info">
        <span class="dv-stat-val">{{ svc.stats().remaining_videos || 0 }}</span>
        <span class="dv-stat-label">Remaining</span>
      </div>
    </div>
    <div class="dv-stat-card">
      <div class="dv-stat-icon" style="--sc:#f59e0b"><i class="fas fa-gauge-high"></i></div>
      <div class="dv-stat-info">
        <span class="dv-stat-val">{{ svc.stats().quota?.uploads_remaining ?? 6 }}</span>
        <span class="dv-stat-label">Quota Left</span>
      </div>
    </div>
    <div class="dv-stat-card">
      <div class="dv-stat-icon" style="--sc:#7c3aed"><i class="fas fa-folder-open"></i></div>
      <div class="dv-stat-info">
        <span class="dv-stat-val">{{ svc.stats().total_drive_videos || 0 }}</span>
        <span class="dv-stat-label">Drive Videos</span>
      </div>
    </div>
  </div>

  <!-- ═══════ AUTH STATUS ═══════ -->
  <div class="dv-auth-card" *ngIf="!svc.authStatus().authenticated">
    <div class="dv-auth-icon">🔐</div>
    <div class="dv-auth-body">
      <h3 class="dv-auth-title">Connect Google Account</h3>
      <p class="dv-auth-desc">Authorize Google Drive (read) and YouTube (upload) to start the pipeline.</p>
      <div class="dv-auth-scopes">
        <span class="dv-scope" [class.scope-ok]="svc.authStatus().drive_connected">
          <i class="fas" [ngClass]="svc.authStatus().drive_connected ? 'fa-check-circle' : 'fa-times-circle'"></i>
          Google Drive
        </span>
        <span class="dv-scope" [class.scope-ok]="svc.authStatus().youtube_connected">
          <i class="fas" [ngClass]="svc.authStatus().youtube_connected ? 'fa-check-circle' : 'fa-times-circle'"></i>
          YouTube Upload
        </span>
      </div>
      <button class="btn-connect" (click)="svc.connectGoogle()">
        <i class="fab fa-google"></i> Connect Google Account
      </button>
    </div>
  </div>

  <div class="dv-auth-mini" *ngIf="svc.authStatus().authenticated">
    <span class="dv-scope scope-ok"><i class="fas fa-check-circle"></i> Drive</span>
    <span class="dv-scope scope-ok"><i class="fas fa-check-circle"></i> YouTube</span>
    <span class="dv-auth-msg">{{ svc.authStatus().message }}</span>
  </div>

  <!-- ═══════ MAIN GRID ═══════ -->
  <div class="dv-grid">
    <!-- ─── DAILY QUEUE PANEL ─── -->
    <div class="dv-card dv-card-queue">
      <div class="dv-card-hd">
        <span>📋 Today's Upload Queue</span>
        <span class="dv-card-badge">{{ svc.queue().length }} Videos</span>
      </div>
      <div class="dv-queue-list" *ngIf="svc.queue().length > 0">
        <div class="dv-queue-item" *ngFor="let q of svc.queue(); let i = index" [class]="'qi-' + q.status">
          <div class="qi-header">
            <div class="qi-slot">
              <span class="qi-slot-num">{{ i + 1 }}</span>
              <span class="qi-slot-name">{{ q.slot_name | titlecase }}</span>
            </div>
            <div class="qi-time">
              <i class="fas fa-clock"></i> {{ q.scheduled_time }}
            </div>
            <div class="qi-status-badge" [class]="'qsb-' + q.status">
              {{ q.status }}
            </div>
          </div>
          <div class="qi-body">
            <div class="qi-title-row">
              <input class="qi-title-input" [value]="q.title" (blur)="updateTitle(q, $event)" placeholder="Video title...">
            </div>
            <div class="qi-meta">
              <span class="qi-size"><i class="fas fa-file-video"></i> {{ q.size_mb }} MB</span>
              <span class="qi-file" [title]="q.filename">{{ q.filename?.substring(0, 35) }}{{ q.filename?.length > 35 ? '...' : '' }}</span>
            </div>
            <div class="qi-reason">
              <i class="fas fa-lightbulb"></i> {{ q.time_reason }}
            </div>
          </div>
          <div class="qi-actions">
            <select class="qi-privacy" [ngModel]="q.privacy" (ngModelChange)="updatePrivacy(q, $event)">
              <option value="public">Public</option>
              <option value="unlisted">Unlisted</option>
              <option value="private">Private</option>
            </select>
            <button class="qi-btn qi-upload" (click)="svc.uploadSingle(q.drive_file_id)" title="Upload now">
              <i class="fas fa-cloud-arrow-up"></i>
            </button>
            <button class="qi-btn qi-remove" (click)="svc.removeQueueItem(q._id)" title="Remove">
              <i class="fas fa-trash"></i>
            </button>
          </div>
        </div>
      </div>
      <div class="dv-empty" *ngIf="svc.queue().length === 0">
        <i class="fas fa-calendar-xmark"></i>
        <p>No videos queued for today</p>
        <button class="btn-generate-sm" (click)="svc.generateQueue()">Generate Queue</button>
      </div>
    </div>

    <!-- ─── PIPELINE STEPS ─── -->
    <div class="dv-card dv-card-steps">
      <div class="dv-card-hd">
        <span>⚙️ Pipeline Steps</span>
        <span class="dv-card-badge" *ngIf="svc.pipelineStatus().last_run">
          Last: {{ svc.pipelineStatus().last_run | date:'short' }}
        </span>
      </div>
      <div class="dv-steps">
        <div class="dv-step" *ngFor="let s of svc.pipelineStatus().steps; let i = index">
          <div class="ds-num" [class]="'dsn-' + s.status">{{ i + 1 }}</div>
          <div class="ds-body">
            <span class="ds-name">{{ s.name }}</span>
            <span class="ds-msg">{{ s.message }}</span>
          </div>
          <div class="ds-badge" [class]="'dsb-' + s.status">
            <i class="fas" [ngClass]="{
              'fa-check': s.status === 'completed',
              'fa-spinner fa-spin': s.status === 'running',
              'fa-clock': s.status === 'pending',
              'fa-times': s.status === 'failed'
            }"></i>
          </div>
        </div>
        <div class="dv-empty" *ngIf="!svc.pipelineStatus().steps?.length">
          <i class="fas fa-robot"></i>
          <p>Click "Run Pipeline" to start</p>
        </div>
      </div>
    </div>

    <!-- ─── DRIVE VIDEOS LIST ─── -->
    <div class="dv-card dv-card-drive">
      <div class="dv-card-hd">
        <span>📂 Drive Videos</span>
        <button class="dv-card-btn" (click)="svc.loadDriveVideos()" [disabled]="svc.loading()">
          <i class="fas fa-sync" [class.fa-spin]="svc.loading()"></i> Scan
        </button>
      </div>
      <div class="dv-drive-list" *ngIf="svc.driveVideos().length > 0">
        <div class="dv-drive-item" *ngFor="let v of svc.driveVideos(); let i = index">
          <div class="di-idx">{{ i + 1 }}</div>
          <div class="di-thumb" *ngIf="v.thumbnail_link">
            <img [src]="v.thumbnail_link" alt="thumb" loading="lazy">
          </div>
          <div class="di-thumb di-thumb-placeholder" *ngIf="!v.thumbnail_link">
            <i class="fas fa-video"></i>
          </div>
          <div class="di-info">
            <span class="di-name">{{ v.generated_title || v.name }}</span>
            <span class="di-meta">{{ v.size_mb }} MB · {{ v.mime_type }}</span>
          </div>
          <button class="di-upload-btn" (click)="svc.uploadSingle(v.file_id)" title="Upload now">
            <i class="fas fa-cloud-arrow-up"></i>
          </button>
        </div>
      </div>
      <div class="dv-empty" *ngIf="svc.driveVideos().length === 0 && !svc.loading()">
        <i class="fas fa-folder-open"></i>
        <p>Click "Scan" to load videos from Drive</p>
      </div>
      <div class="dv-empty" *ngIf="svc.loading()">
        <i class="fas fa-spinner fa-spin"></i>
        <p>Scanning Google Drive folders...</p>
      </div>
    </div>

    <!-- ─── SCHEDULE CONFIG ─── -->
    <div class="dv-card dv-card-schedule">
      <div class="dv-card-hd">
        <span>🕐 Upload Schedule</span>
        <span class="dv-card-badge">IST Timezone</span>
      </div>
      <div class="dv-schedule-timeline">
        <div class="st-slot" *ngFor="let slot of scheduleSlots">
          <div class="st-time">{{ slot.time }}</div>
          <div class="st-line"></div>
          <div class="st-label">{{ slot.slot_name | titlecase }}</div>
          <div class="st-reason">{{ slot.reason }}</div>
          <div class="st-confidence">
            <div class="st-conf-bar" [style.width.%]="slot.confidence"></div>
            <span>{{ slot.confidence }}%</span>
          </div>
        </div>
      </div>
      <div class="dv-schedule-config" *ngIf="svc.schedule().config">
        <div class="sc-row">
          <span class="sc-label">Daily Uploads</span>
          <span class="sc-val">{{ svc.schedule().config?.daily_uploads || 3 }}</span>
        </div>
        <div class="sc-row">
          <span class="sc-label">Default Privacy</span>
          <span class="sc-val sc-privacy">{{ svc.schedule().config?.default_privacy || 'public' }}</span>
        </div>
        <div class="sc-row">
          <span class="sc-label">Weekend Shift</span>
          <span class="sc-val sc-adj">+1hr morning</span>
        </div>
        <div class="sc-row">
          <span class="sc-label">Jitter Range</span>
          <span class="sc-val sc-adj">±15 min</span>
        </div>
      </div>

      <!-- Weekly Forecast -->
      <div class="dv-forecast" *ngIf="svc.schedule().forecast?.length">
        <div class="df-title">📅 7-Day Forecast</div>
        <div class="df-grid">
          <div class="df-day" *ngFor="let day of svc.schedule().forecast"
               [class.df-today]="day.date === todayStr"
               [class.df-weekend]="day.is_weekend">
            <div class="df-name">{{ day.day_name?.substring(0, 3) }}</div>
            <div class="df-count">{{ day.upload_count }}</div>
            <div class="df-tag" *ngIf="day.is_weekend">WE</div>
            <div class="df-tag df-holiday" *ngIf="day.is_holiday">HOL</div>
          </div>
        </div>
      </div>
    </div>

    <!-- ─── UPLOAD HISTORY ─── -->
    <div class="dv-card dv-card-history">
      <div class="dv-card-hd">
        <span>📜 Upload History</span>
        <button class="dv-card-btn" (click)="svc.loadHistory()">
          <i class="fas fa-refresh"></i> Refresh
        </button>
      </div>
      <div class="dv-history-list" *ngIf="svc.history().length > 0">
        <div class="dv-hist-item" *ngFor="let h of svc.history()">
          <div class="hi-status" [class]="'his-' + h.status">
            <i class="fas" [ngClass]="h.status === 'uploaded' ? 'fa-check-circle' : 'fa-times-circle'"></i>
          </div>
          <div class="hi-info">
            <span class="hi-title">{{ h.metadata?.title || h.drive_file_id?.substring(0, 20) }}</span>
            <span class="hi-date">{{ h.uploaded_at | date:'medium' }}</span>
          </div>
          <a *ngIf="h.youtube_video_id" class="hi-link"
             [href]="'https://youtube.com/watch?v=' + h.youtube_video_id" target="_blank">
            <i class="fab fa-youtube"></i> Watch
          </a>
        </div>
      </div>
      <div class="dv-empty" *ngIf="svc.history().length === 0">
        <i class="fas fa-history"></i>
        <p>No upload history yet</p>
      </div>
    </div>

    <!-- ─── EMAIL & NOTIFICATIONS ─── -->
    <div class="dv-card dv-card-notif">
      <div class="dv-card-hd"><span>📧 Email Reports</span></div>
      <div class="dv-notif-info">
        <div class="ni-row">
          <i class="fas fa-envelope" style="color:#f43f5e"></i>
          <div>
            <span class="ni-label">Upload Reports</span>
            <span class="ni-val">ayyapparayudu.ravuvari&#64;gmail.com</span>
          </div>
          <span class="ni-badge ni-active">Active</span>
        </div>
        <div class="ni-row">
          <i class="fas fa-clock" style="color:#7c3aed"></i>
          <div>
            <span class="ni-label">Daily Summary</span>
            <span class="ni-val">After each pipeline run</span>
          </div>
          <span class="ni-badge ni-active">Auto</span>
        </div>
        <div class="ni-row">
          <i class="fas fa-chart-bar" style="color:#f59e0b"></i>
          <div>
            <span class="ni-label">Report Contents</span>
            <span class="ni-val">Upload results, YouTube links, stats</span>
          </div>
          <span class="ni-badge ni-info">HTML</span>
        </div>
        <p class="ni-hint">Rich HTML email reports sent after each pipeline run with video links and stats.</p>
      </div>
    </div>
  </div>
</div>
`,
  styles: [`
/* ═══ PAGE LAYOUT ═══ */
.dv-page { padding:0; }
.dv-header { display:flex; align-items:flex-start; justify-content:space-between; margin-bottom:20px; gap:16px; flex-wrap:wrap; }
.dv-header-left { }
.dv-title { font-family:var(--ag-font-display); font-size:2rem; font-weight:900; background:linear-gradient(135deg,#f43f5e,#7c3aed,#06b6d4); -webkit-background-clip:text; -webkit-text-fill-color:transparent; background-clip:text; display:flex; align-items:center; gap:12px; }
.dv-title-icon { -webkit-text-fill-color:initial; }
.dv-subtitle { color:var(--ag-text-muted); font-size:.85rem; margin-top:4px; }
.dv-header-actions { display:flex; align-items:center; gap:10px; flex-wrap:wrap; }

/* Status Pill */
.dv-status-pill { display:flex; align-items:center; gap:6px; padding:6px 14px; border-radius:20px; font-size:.75rem; font-weight:700; }
.sp-dot { width:8px; height:8px; border-radius:50%; }
.sp-idle { background:rgba(107,107,128,.1); border:1px solid rgba(107,107,128,.2); color:#9ca3af; .sp-dot { background:#9ca3af; } }
.sp-running { background:rgba(59,130,246,.1); border:1px solid rgba(59,130,246,.25); color:#3b82f6; .sp-dot { background:#3b82f6; animation:ag-pulse 1.5s infinite; } }
.sp-completed { background:rgba(16,185,129,.1); border:1px solid rgba(16,185,129,.25); color:#10b981; .sp-dot { background:#10b981; } }
.sp-failed { background:rgba(239,68,68,.1); border:1px solid rgba(239,68,68,.25); color:#ef4444; .sp-dot { background:#ef4444; } }

/* Buttons */
.btn-run { background:linear-gradient(135deg,#f43f5e,#7c3aed); color:#fff; border:none; padding:10px 20px; border-radius:10px; font-weight:700; font-size:.85rem; cursor:pointer; display:flex; align-items:center; gap:8px; transition:all .2s; }
.btn-run:hover { transform:translateY(-2px); box-shadow:0 4px 25px rgba(244,63,94,.4); }
.btn-run:disabled { opacity:.5; cursor:not-allowed; transform:none; }
.btn-generate { background:rgba(16,185,129,.12); color:#10b981; border:1px solid rgba(16,185,129,.25); padding:10px 18px; border-radius:10px; font-weight:700; font-size:.85rem; cursor:pointer; display:flex; align-items:center; gap:8px; transition:all .2s; }
.btn-generate:hover { background:rgba(16,185,129,.2); }
.btn-generate:disabled { opacity:.5; }
.btn-reset { background:rgba(255,255,255,.05); color:var(--ag-text-muted); border:1px solid rgba(255,255,255,.1); padding:10px 14px; border-radius:10px; cursor:pointer; transition:all .2s; }
.btn-reset:hover { color:var(--ag-text-primary); background:rgba(255,255,255,.1); }

/* ═══ PROGRESS BANNER ═══ */
.dv-progress-banner { margin-bottom:18px; padding:14px 20px; background:rgba(15,15,35,.8); border:1px solid rgba(124,58,237,.2); border-radius:12px; }
.dv-progress-bar { height:6px; background:rgba(255,255,255,.06); border-radius:4px; overflow:hidden; margin-bottom:8px; }
.dv-progress-fill { height:100%; background:linear-gradient(90deg,#f43f5e,#7c3aed,#06b6d4); border-radius:4px; transition:width .5s ease; position:relative; }
.dv-progress-fill::after { content:''; position:absolute; top:0;right:0;bottom:0; width:60px; background:linear-gradient(90deg,transparent,rgba(255,255,255,.3)); animation:shimmer 1.5s infinite; }
@keyframes shimmer { 0%{transform:translateX(-60px)} 100%{transform:translateX(60px)} }
.dv-progress-info { display:flex; align-items:center; gap:12px; }
.dv-progress-pct { font-size:.85rem; font-weight:800; color:#7c3aed; font-family:var(--ag-font-display); }
.dv-progress-msg { font-size:.78rem; color:var(--ag-text-muted); }

/* ═══ STATS ROW ═══ */
.dv-stats-row { display:grid; grid-template-columns:repeat(5,1fr); gap:12px; margin-bottom:18px; }
.dv-stat-card { display:flex; align-items:center; gap:12px; padding:16px; background:rgba(15,15,35,.7); border:1px solid rgba(255,255,255,.06); border-radius:12px; backdrop-filter:blur(12px); transition:all .2s; }
.dv-stat-card:hover { border-color:rgba(124,58,237,.2); transform:translateY(-2px); }
.dv-stat-icon { width:40px; height:40px; border-radius:10px; display:flex; align-items:center; justify-content:center; font-size:1rem; background:color-mix(in srgb, var(--sc) 12%, transparent); color:var(--sc); flex-shrink:0; }
.dv-stat-info { display:flex; flex-direction:column; }
.dv-stat-val { font-size:1.3rem; font-weight:800; font-family:var(--ag-font-display); }
.dv-stat-label { font-size:.68rem; color:var(--ag-text-muted); text-transform:uppercase; letter-spacing:.5px; }

/* ═══ AUTH CARD ═══ */
.dv-auth-card { display:flex; align-items:center; gap:24px; padding:24px; background:linear-gradient(135deg,rgba(244,63,94,.06),rgba(124,58,237,.04)); border:1px solid rgba(244,63,94,.15); border-radius:14px; margin-bottom:18px; }
.dv-auth-icon { font-size:2.5rem; }
.dv-auth-body { flex:1; }
.dv-auth-title { font-size:1.1rem; font-weight:700; margin-bottom:6px; }
.dv-auth-desc { color:var(--ag-text-muted); font-size:.82rem; margin-bottom:12px; }
.dv-auth-scopes { display:flex; gap:12px; margin-bottom:14px; }
.dv-scope { display:flex; align-items:center; gap:6px; font-size:.78rem; font-weight:600; color:#ef4444; padding:4px 12px; border-radius:8px; background:rgba(239,68,68,.08); }
.scope-ok { color:#10b981!important; background:rgba(16,185,129,.08)!important; }
.btn-connect { background:linear-gradient(135deg,#4285f4,#34a853); color:#fff; border:none; padding:12px 24px; border-radius:10px; font-weight:700; font-size:.88rem; cursor:pointer; display:flex; align-items:center; gap:8px; transition:all .2s; }
.btn-connect:hover { transform:translateY(-2px); box-shadow:0 4px 20px rgba(66,133,244,.4); }
.dv-auth-mini { display:flex; align-items:center; gap:12px; margin-bottom:16px; padding:10px 16px; background:rgba(16,185,129,.05); border:1px solid rgba(16,185,129,.15); border-radius:10px; }
.dv-auth-msg { font-size:.78rem; color:var(--ag-text-muted); margin-left:auto; }

/* ═══ MAIN GRID ═══ */
.dv-grid { display:grid; grid-template-columns:1fr 1fr; gap:16px; }
.dv-card { background:rgba(15,15,35,.7); border:1px solid rgba(255,255,255,.06); border-radius:14px; padding:20px; backdrop-filter:blur(16px); transition:border-color .3s; }
.dv-card:hover { border-color:rgba(124,58,237,.15); }
.dv-card-hd { display:flex; align-items:center; justify-content:space-between; font-weight:700; font-size:.92rem; margin-bottom:16px; }
.dv-card-badge { font-size:.68rem; font-weight:700; padding:3px 10px; border-radius:16px; background:rgba(124,58,237,.12); color:#7c3aed; }
.dv-card-btn { background:rgba(255,255,255,.06); color:var(--ag-text-muted); border:1px solid rgba(255,255,255,.1); padding:6px 14px; border-radius:8px; font-size:.75rem; font-weight:600; cursor:pointer; display:flex; align-items:center; gap:6px; transition:all .2s; }
.dv-card-btn:hover { color:var(--ag-text-primary); background:rgba(255,255,255,.1); }
.dv-card-btn:disabled { opacity:.5; }
.dv-empty { text-align:center; padding:30px; color:var(--ag-text-muted); font-size:.85rem; i { font-size:1.5rem; margin-bottom:8px; display:block; opacity:.4; } p { margin:0 0 12px; } }

/* ═══ QUEUE ═══ */
.dv-card-queue { grid-column:1; border-color:rgba(16,185,129,.1); }
.dv-queue-list { display:flex; flex-direction:column; gap:10px; max-height:420px; overflow-y:auto; }
.dv-queue-item { background:rgba(255,255,255,.02); border:1px solid rgba(255,255,255,.05); border-radius:12px; padding:14px; transition:all .2s; }
.dv-queue-item:hover { border-color:rgba(16,185,129,.2); background:rgba(16,185,129,.02); }
.qi-uploaded { border-color:rgba(16,185,129,.25)!important; }
.qi-failed { border-color:rgba(239,68,68,.25)!important; }
.qi-header { display:flex; align-items:center; gap:10px; margin-bottom:10px; }
.qi-slot { display:flex; align-items:center; gap:6px; }
.qi-slot-num { width:24px; height:24px; border-radius:50%; background:linear-gradient(135deg,#f43f5e,#7c3aed); color:#fff; display:flex; align-items:center; justify-content:center; font-size:.7rem; font-weight:700; flex-shrink:0; }
.qi-slot-name { font-size:.72rem; font-weight:600; color:var(--ag-text-muted); text-transform:uppercase; letter-spacing:.3px; }
.qi-time { display:flex; align-items:center; gap:4px; font-size:.82rem; font-weight:700; color:#06b6d4; margin-left:auto; }
.qi-status-badge { font-size:.65rem; font-weight:700; padding:2px 8px; border-radius:12px; text-transform:uppercase; }
.qsb-queued { background:rgba(59,130,246,.12); color:#3b82f6; }
.qsb-uploaded { background:rgba(16,185,129,.12); color:#10b981; }
.qsb-failed { background:rgba(239,68,68,.12); color:#ef4444; }
.qi-body { margin-bottom:10px; }
.qi-title-row { margin-bottom:6px; }
.qi-title-input { width:100%; background:rgba(255,255,255,.04); border:1px solid rgba(255,255,255,.08); border-radius:8px; padding:8px 12px; color:var(--ag-text-primary); font-size:.82rem; font-weight:600; outline:none; transition:border-color .2s; }
.qi-title-input:focus { border-color:rgba(124,58,237,.4); }
.qi-meta { display:flex; align-items:center; gap:12px; font-size:.72rem; color:var(--ag-text-muted); margin-bottom:4px; }
.qi-size { color:#f59e0b; font-weight:600; }
.qi-reason { font-size:.68rem; color:var(--ag-text-muted); font-style:italic; display:flex; align-items:center; gap:4px; i { color:#f59e0b; } }
.qi-actions { display:flex; align-items:center; gap:8px; }
.qi-privacy { background:rgba(255,255,255,.04); border:1px solid rgba(255,255,255,.08); border-radius:8px; padding:6px 10px; color:var(--ag-text-primary); font-size:.75rem; outline:none; cursor:pointer; }
.qi-btn { width:32px; height:32px; border-radius:8px; border:1px solid rgba(255,255,255,.08); background:rgba(255,255,255,.04); color:var(--ag-text-muted); display:flex; align-items:center; justify-content:center; cursor:pointer; transition:all .2s; }
.qi-upload:hover { background:rgba(16,185,129,.15); color:#10b981; border-color:rgba(16,185,129,.3); }
.qi-remove:hover { background:rgba(239,68,68,.15); color:#ef4444; border-color:rgba(239,68,68,.3); }
.btn-generate-sm { background:linear-gradient(135deg,#10b981,#06b6d4); color:#fff; border:none; padding:8px 16px; border-radius:8px; font-weight:700; font-size:.78rem; cursor:pointer; }

/* ═══ PIPELINE STEPS ═══ */
.dv-card-steps { grid-column:2; border-color:rgba(124,58,237,.1); }
.dv-steps { display:flex; flex-direction:column; gap:6px; max-height:420px; overflow-y:auto; }
.dv-step { display:flex; align-items:center; gap:10px; padding:10px; border-radius:10px; background:rgba(255,255,255,.01); border:1px solid rgba(255,255,255,.03); transition:all .2s; }
.ds-num { width:28px; height:28px; border-radius:50%; display:flex; align-items:center; justify-content:center; font-size:.72rem; font-weight:700; flex-shrink:0; }
.dsn-completed { background:rgba(16,185,129,.15); color:#10b981; }
.dsn-running { background:rgba(59,130,246,.15); color:#3b82f6; }
.dsn-pending { background:rgba(107,107,128,.1); color:#6b7280; }
.dsn-failed { background:rgba(239,68,68,.15); color:#ef4444; }
.ds-body { flex:1; min-width:0; }
.ds-name { display:block; font-size:.8rem; font-weight:600; }
.ds-msg { display:block; font-size:.68rem; color:var(--ag-text-muted); margin-top:2px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.ds-badge { width:24px; height:24px; border-radius:50%; display:flex; align-items:center; justify-content:center; font-size:.65rem; flex-shrink:0; }
.dsb-completed { color:#10b981; }
.dsb-running { color:#3b82f6; }
.dsb-pending { color:#6b7280; }
.dsb-failed { color:#ef4444; }

/* ═══ DRIVE LIST ═══ */
.dv-card-drive { grid-column:1; border-color:rgba(244,63,94,.1); }
.dv-drive-list { display:flex; flex-direction:column; gap:6px; max-height:340px; overflow-y:auto; }
.dv-drive-item { display:flex; align-items:center; gap:10px; padding:10px; border-radius:10px; background:rgba(255,255,255,.02); border:1px solid rgba(255,255,255,.04); transition:all .2s; cursor:default; }
.dv-drive-item:hover { border-color:rgba(244,63,94,.2); background:rgba(244,63,94,.02); }
.di-idx { font-size:.72rem; font-weight:700; color:var(--ag-text-muted); width:24px; text-align:center; flex-shrink:0; }
.di-thumb { width:48px; height:36px; border-radius:6px; overflow:hidden; flex-shrink:0; background:rgba(255,255,255,.04); }
.di-thumb img { width:100%; height:100%; object-fit:cover; }
.di-thumb-placeholder { display:flex; align-items:center; justify-content:center; color:var(--ag-text-muted); font-size:.8rem; }
.di-info { flex:1; min-width:0; }
.di-name { display:block; font-size:.8rem; font-weight:600; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.di-meta { display:block; font-size:.68rem; color:var(--ag-text-muted); margin-top:2px; }
.di-upload-btn { width:32px; height:32px; border-radius:8px; border:1px solid rgba(16,185,129,.2); background:rgba(16,185,129,.06); color:#10b981; display:flex; align-items:center; justify-content:center; cursor:pointer; transition:all .2s; flex-shrink:0; }
.di-upload-btn:hover { background:rgba(16,185,129,.2); transform:scale(1.1); }

/* ═══ SCHEDULE ═══ */
.dv-card-schedule { grid-column:2; border-color:rgba(6,182,212,.1); }
.dv-schedule-timeline { display:flex; flex-direction:column; gap:10px; margin-bottom:16px; }
.st-slot { display:flex; align-items:center; gap:12px; padding:12px; background:rgba(255,255,255,.02); border:1px solid rgba(255,255,255,.04); border-radius:10px; }
.st-time { font-size:1rem; font-weight:800; color:#06b6d4; font-family:var(--ag-font-display); min-width:60px; }
.st-line { width:2px; height:28px; background:linear-gradient(180deg,#06b6d4,#7c3aed); border-radius:2px; }
.st-label { font-size:.78rem; font-weight:600; min-width:70px; }
.st-reason { flex:1; font-size:.68rem; color:var(--ag-text-muted); }
.st-confidence { display:flex; align-items:center; gap:6px; min-width:80px; }
.st-conf-bar { height:4px; background:linear-gradient(90deg,#10b981,#06b6d4); border-radius:4px; max-width:50px; }
.st-confidence span { font-size:.65rem; font-weight:700; color:#10b981; }
.dv-schedule-config { padding:12px; background:rgba(255,255,255,.02); border-radius:10px; border:1px solid rgba(255,255,255,.04); margin-bottom:14px; }
.sc-row { display:flex; align-items:center; justify-content:space-between; padding:6px 0; }
.sc-row:not(:last-child) { border-bottom:1px solid rgba(255,255,255,.04); }
.sc-label { font-size:.72rem; color:var(--ag-text-muted); text-transform:uppercase; letter-spacing:.3px; }
.sc-val { font-size:.82rem; font-weight:600; }
.sc-privacy { color:#10b981; text-transform:capitalize; }
.sc-adj { color:#f59e0b; font-style:italic; }
.dv-forecast { }
.df-title { font-size:.78rem; font-weight:700; color:var(--ag-text-muted); margin-bottom:10px; }
.df-grid { display:grid; grid-template-columns:repeat(7,1fr); gap:6px; }
.df-day { text-align:center; padding:10px 6px; border-radius:8px; background:rgba(255,255,255,.02); border:1px solid rgba(255,255,255,.04); transition:all .2s; }
.df-today { border-color:rgba(124,58,237,.3)!important; background:rgba(124,58,237,.06)!important; }
.df-weekend { background:rgba(244,63,94,.03); }
.df-name { font-size:.68rem; font-weight:700; color:var(--ag-text-muted); margin-bottom:4px; }
.df-count { font-size:1.1rem; font-weight:800; color:var(--ag-text-primary); font-family:var(--ag-font-display); }
.df-tag { font-size:.55rem; font-weight:700; padding:1px 6px; border-radius:8px; background:rgba(244,63,94,.12); color:#f43f5e; margin-top:4px; display:inline-block; }
.df-holiday { background:rgba(251,191,36,.12)!important; color:#fbbf24!important; }

/* ═══ HISTORY ═══ */
.dv-card-history { grid-column:1; border-color:rgba(251,191,36,.1); }
.dv-history-list { display:flex; flex-direction:column; gap:6px; max-height:280px; overflow-y:auto; }
.dv-hist-item { display:flex; align-items:center; gap:10px; padding:10px; border-radius:10px; background:rgba(255,255,255,.02); border:1px solid rgba(255,255,255,.04); transition:all .2s; }
.dv-hist-item:hover { border-color:rgba(251,191,36,.2); }
.hi-status { width:28px; height:28px; border-radius:50%; display:flex; align-items:center; justify-content:center; font-size:.82rem; flex-shrink:0; }
.his-uploaded { background:rgba(16,185,129,.12); color:#10b981; }
.his-failed { background:rgba(239,68,68,.12); color:#ef4444; }
.hi-info { flex:1; min-width:0; }
.hi-title { display:block; font-size:.8rem; font-weight:600; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.hi-date { display:block; font-size:.68rem; color:var(--ag-text-muted); margin-top:2px; }
.hi-link { display:flex; align-items:center; gap:4px; color:#ef4444; font-size:.78rem; font-weight:600; text-decoration:none; padding:6px 12px; border-radius:8px; background:rgba(239,68,68,.06); border:1px solid rgba(239,68,68,.15); transition:all .2s; flex-shrink:0; }
.hi-link:hover { background:rgba(239,68,68,.15); }

/* ═══ NOTIFICATIONS ═══ */
.dv-card-notif { grid-column:2; border-color:rgba(244,63,94,.1); }
.dv-notif-info { display:flex; flex-direction:column; gap:10px; }
.ni-row { display:flex; align-items:center; gap:12px; padding:12px; border-radius:10px; background:rgba(255,255,255,.02); border:1px solid rgba(255,255,255,.04); }
.ni-row i { font-size:1rem; flex-shrink:0; }
.ni-label { display:block; font-size:.68rem; color:var(--ag-text-muted); text-transform:uppercase; letter-spacing:.3px; }
.ni-val { display:block; font-size:.8rem; font-weight:600; margin-top:2px; }
.ni-badge { font-size:.65rem; font-weight:700; padding:3px 10px; border-radius:12px; margin-left:auto; flex-shrink:0; text-transform:uppercase; letter-spacing:.3px; }
.ni-active { background:rgba(16,185,129,.12); color:#10b981; }
.ni-info { background:rgba(124,58,237,.12); color:#7c3aed; }
.ni-hint { font-size:.72rem; color:var(--ag-text-muted); font-style:italic; margin-top:4px; }

/* ═══ RESPONSIVE ═══ */
@media(max-width:1200px) { .dv-stats-row { grid-template-columns:repeat(3,1fr); } }
@media(max-width:1024px) { .dv-grid { grid-template-columns:1fr; } .dv-card-queue,.dv-card-steps,.dv-card-drive,.dv-card-schedule,.dv-card-history,.dv-card-notif { grid-column:1; } }
@media(max-width:768px) { .dv-stats-row { grid-template-columns:repeat(2,1fr); } .dv-header { flex-direction:column; } }
  `]
})
export class DriveVideosComponent implements OnInit, OnDestroy {
  scheduleSlots: any[] = [];
  todayStr = new Date().toISOString().split('T')[0];

  constructor(public svc: DrivePipelineService) {
    // React to schedule changes
    effect(() => {
      const sched = this.svc.schedule();
      if (sched?.forecast?.length) {
        const today = sched.forecast.find((d: any) => d.date === this.todayStr);
        this.scheduleSlots = today?.slots || sched.forecast[0]?.slots || [];
      }
    });
  }

  ngOnInit(): void {
    this.svc.checkAuthStatus();
    this.svc.loadQueue();
    this.svc.loadPipelineStatus();
    this.svc.loadHistory();
    this.svc.loadStats();
    this.svc.loadSchedule();
  }

  ngOnDestroy(): void {
    this.svc.stopPolling();
  }

  updateTitle(q: any, event: Event): void {
    const val = (event.target as HTMLInputElement).value;
    if (val && val !== q.title) {
      this.svc.updateQueueItem(q._id, { title: val });
    }
  }

  updatePrivacy(q: any, privacy: string): void {
    this.svc.updateQueueItem(q._id, { privacy });
  }
}
