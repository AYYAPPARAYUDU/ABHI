import { Component } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { GlassCardComponent } from '../shared/components/glass-card/glass-card.component';

@Component({
  selector: 'ag-settings',
  standalone: true,
  imports: [CommonModule, FormsModule, GlassCardComponent],
  template: `
    <div class="settings">
      <div class="settings__header ag-animate-fade">
        <h1 class="page-title">Settings & Integrations</h1>
        <p class="page-subtitle">Configure your Blast agent</p>
      </div>

      <div class="settings__grid">
        <!-- OAuth -->
        <ag-glass-card title="YouTube Connection" subtitle="Google OAuth 2.0" [accent]="true" class="ag-animate-slide ag-stagger-1">
          <div class="connection-status">
            <div class="connection-status__icon connected">
              <i class="fas fa-check-circle"></i>
            </div>
            <div class="connection-status__info">
              <span class="connection-status__label">Connected Channel</span>
              <span class="connection-status__value">BLAST (&#64;BLAST.5)</span>
            </div>
          </div>
          <div class="settings-form">
            <label class="settings-label">Channel ID</label>
            <input class="ag-input" value="UC_BLAST5_CHANNEL_ID" readonly />
            <label class="settings-label">Scopes</label>
            <div class="scope-list">
              <span class="ag-badge ag-badge-success">youtube.upload</span>
              <span class="ag-badge ag-badge-success">youtube.readonly</span>
              <span class="ag-badge ag-badge-success">yt-analytics.readonly</span>
            </div>
            <button class="ag-btn ag-btn-ghost" style="margin-top: 16px"><i class="fas fa-refresh"></i> Reconnect</button>
          </div>
        </ag-glass-card>

        <!-- API Keys -->
        <ag-glass-card title="API Keys" subtitle="External service credentials" class="ag-animate-slide ag-stagger-2">
          <div class="settings-form">
            <label class="settings-label">LLM API Key (OpenAI / Gemini)</label>
            <input class="ag-input" type="password" placeholder="sk-..." [(ngModel)]="llmKey" />
            <label class="settings-label">Google Cloud Project ID</label>
            <input class="ag-input" placeholder="my-project-id" [(ngModel)]="gcpProject" />
            <label class="settings-label">Google TTS API Key</label>
            <input class="ag-input" type="password" placeholder="AIza..." [(ngModel)]="ttsKey" />
            <button class="ag-btn ag-btn-primary" style="margin-top: 16px"><i class="fas fa-save"></i> Save Keys</button>
          </div>
        </ag-glass-card>

        <!-- Upload Defaults -->
        <ag-glass-card title="Upload Defaults" subtitle="Default video settings" class="ag-animate-slide ag-stagger-3">
          <div class="settings-form">
            <label class="settings-label">Default Language</label>
            <select class="ag-select" [(ngModel)]="defaultLang">
              <option value="en">English</option>
              <option value="hi">Hindi</option>
              <option value="en-hi">English + Hindi</option>
            </select>
            <label class="settings-label">Default Category</label>
            <select class="ag-select" [(ngModel)]="defaultCategory">
              <option value="gaming">Gaming</option>
              <option value="tech">Science & Technology</option>
              <option value="entertainment">Entertainment</option>
              <option value="education">Education</option>
            </select>
            <label class="settings-label">Auto-Approve Scripts</label>
            <div class="toggle-row">
              <span>Enable automatic approval for generated scripts</span>
              <label class="toggle">
                <input type="checkbox" [(ngModel)]="autoApprove">
                <span class="toggle__slider"></span>
              </label>
            </div>
            <label class="settings-label">Daily Pipeline</label>
            <div class="toggle-row">
              <span>Run full pipeline automatically every day</span>
              <label class="toggle">
                <input type="checkbox" [(ngModel)]="dailyPipeline" checked>
                <span class="toggle__slider"></span>
              </label>
            </div>
          </div>
        </ag-glass-card>

        <!-- Voice Settings -->
        <ag-glass-card title="Voice Agent" subtitle="Krishna wake word settings" class="ag-animate-slide ag-stagger-4">
          <div class="settings-form">
            <label class="settings-label">Wake Word</label>
            <input class="ag-input" value="Krishna" readonly />
            <label class="settings-label">TTS Voice</label>
            <select class="ag-select" [(ngModel)]="ttsVoice">
              <option value="en-IN-Standard-D">en-IN-Standard-D (Male)</option>
              <option value="en-IN-Standard-A">en-IN-Standard-A (Female)</option>
              <option value="en-IN-Wavenet-D">en-IN-Wavenet-D (Male HD)</option>
            </select>
            <label class="settings-label">Speaking Rate</label>
            <input class="ag-input" type="number" [(ngModel)]="speakingRate" min="0.5" max="2" step="0.1" />
          </div>
        </ag-glass-card>
      </div>
    </div>
  `,
  styles: [`
    .settings__header { margin-bottom: var(--ag-spacing-xl); }
    .settings__grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: var(--ag-spacing-lg); align-items: start; }
    .page-title {
      font-family: var(--ag-font-display); font-size: 1.8rem; font-weight: 700;
      background: linear-gradient(135deg, var(--ag-text-primary), var(--ag-accent-primary));
      -webkit-background-clip: text; -webkit-text-fill-color: transparent; background-clip: text;
    }
    .page-subtitle { color: var(--ag-text-muted); font-size: 0.9rem; margin-top: 4px; }

    .connection-status {
      display: flex; align-items: center; gap: 14px; padding: 14px;
      border-radius: var(--ag-radius-md); background: rgba(16,185,129,0.08);
      border: 1px solid rgba(16,185,129,0.22); margin-bottom: var(--ag-spacing-lg);
    }
    .connection-status__icon { font-size: 1.5rem; }
    .connection-status__icon.connected { color: #10b981; }
    .connection-status__label { font-size: 0.78rem; color: var(--ag-text-muted); display: block; }
    .connection-status__value { font-weight: 600; font-size: 0.95rem; color: var(--ag-text-primary); }

    .settings-form { display: flex; flex-direction: column; gap: 10px; }
    .settings-label { font-size: 0.8rem; font-weight: 600; color: var(--ag-text-secondary); margin-top: 8px; }
    .scope-list { display: flex; gap: 6px; flex-wrap: wrap; }

    .toggle-row {
      display: flex; align-items: center; justify-content: space-between; gap: 12px;
      padding: 10px 12px; border-radius: var(--ag-radius-md);
      background: rgba(255,255,255,0.03); border: 1px solid var(--ag-border-subtle);
    }
    .toggle-row span { font-size: 0.82rem; color: var(--ag-text-secondary); }
    .toggle { position: relative; width: 44px; height: 24px; flex-shrink: 0; }
    .toggle input { display: none; }
    .toggle__slider {
      position: absolute; inset: 0; border-radius: 12px; background: var(--ag-bg-secondary);
      border: 1px solid var(--ag-border-default); cursor: pointer; transition: all 0.3s;
    }
    .toggle__slider::before {
      content: ''; position: absolute; left: 3px; top: 3px; width: 16px; height: 16px;
      border-radius: 50%; background: var(--ag-text-muted); transition: all 0.3s;
    }
    .toggle input:checked + .toggle__slider {
      background: var(--ag-accent-primary); border-color: var(--ag-accent-primary);
    }
    .toggle input:checked + .toggle__slider::before {
      transform: translateX(20px); background: #0a0a0f;
    }

    @media (max-width: 1024px) { .settings__grid { grid-template-columns: 1fr; } }
  `]
})
export class SettingsComponent {
  llmKey = '';
  gcpProject = '';
  ttsKey = '';
  defaultLang = 'en-hi';
  defaultCategory = 'gaming';
  autoApprove = false;
  dailyPipeline = true;
  ttsVoice = 'en-IN-Standard-D';
  speakingRate = 1.0;
}
