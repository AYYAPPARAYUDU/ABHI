import { AgentApiService } from '../../../core/api/agent-api.service';
import { Component, ChangeDetectionStrategy, inject, computed, AfterViewInit, ElementRef, OnInit, OnDestroy, signal, ViewChild } from '@angular/core';
import { CommonModule } from '@angular/common';
import { Router, RouterModule, NavigationEnd } from '@angular/router';
import { toSignal } from '@angular/core/rxjs-interop';
import { filter, map } from 'rxjs/operators';
import { OperatorStateService } from '../../../core/services/operator-state.service';
import { SidebarService } from '../../../core/services/sidebar.service';
import { UserExperienceMode } from '../../../core/models/agent-experience.model';
import { ThemeService, AbhiTheme } from '../../../core/services/theme.service';
import { SpeechVoiceService, AppLanguage } from '../../../core/services/speech-voice.service';
import { CommunicationsAssistantService } from '../../../core/services/communications-assistant.service';
import { AgentCommandService } from '../../../core/services/agent-command.service';
import { AnimeAnimationService } from '../../../core/services/anime-animation.service';
import { BiometricFaceScannerComponent } from '../../../features/perception/components/biometric-face-scanner/biometric-face-scanner.component';
import { MediaService } from '../../../features/media/services/media.service';
import { MobileScreenHubComponent } from '../../../features/automation/components/mobile-screen-hub/mobile-screen-hub.component';
import { VoiceSettingsCenterComponent } from '../../../shared/ui/voice-settings-center/voice-settings-center.component';

@Component({
  selector: 'app-contextual-topbar',
  standalone: true,
  imports: [
    CommonModule,
    RouterModule,
    BiometricFaceScannerComponent,
    MobileScreenHubComponent,
    VoiceSettingsCenterComponent
  ],
  templateUrl: './contextual-topbar.component.html',
  styleUrl: './contextual-topbar.component.css',
  changeDetection: ChangeDetectionStrategy.OnPush
})
export class ContextualTopbarComponent implements OnInit, OnDestroy, AfterViewInit {
  @ViewChild('mobileHub') mobileHub?: MobileScreenHubComponent;
  @ViewChild('voiceCenter') voiceCenter?: VoiceSettingsCenterComponent;

  readonly stateService = inject(OperatorStateService);
  readonly sidebarService = inject(SidebarService);
  readonly themeService = inject(ThemeService);
  readonly speechVoice = inject(SpeechVoiceService);
  readonly mediaService = inject(MediaService);
  readonly mediaVaultCount = computed(() => this.mediaService.vaultSummary()?.total_count || 0);
  readonly assistantService = inject(CommunicationsAssistantService);
  readonly agentCommand = inject(AgentCommandService);
  readonly animService = inject(AnimeAnimationService);
  private readonly router = inject(Router);
  private readonly hostEl = inject(ElementRef);
  private readonly agentApi = inject(AgentApiService);
  readonly mobileStatus = signal<any>(null);
  private mobilePollInterval: any = null;

  // Theme Side Popup & Mobile Navigation Signals
  readonly isThemeDrawerOpen = signal<boolean>(false);
  readonly isMobileNavOpen = signal<boolean>(false);
  readonly isMoreDropdownOpen = signal<boolean>(false);
  readonly glowMode = signal<'SOFT' | 'VIVID' | 'MINIMAL'>('SOFT');
  readonly contrastMode = signal<'NORMAL' | 'HIGH'>('NORMAL');

  toggleMoreDropdown(event?: MouseEvent): void {
    if (event) event.stopPropagation();
    this.isMoreDropdownOpen.update((v) => !v);
  }

  closeMoreDropdown(): void {
    this.isMoreDropdownOpen.set(false);
  }

  openCommandPalette(): void {
    this.stateService.commandPaletteOpen.set(true);
  }

  readonly isMobileConnected = computed(() => this.mobileStatus()?.connected === true);
  readonly mobileLabel = computed(() => {
    const m = this.mobileStatus();
    if (!m || !m.connected) return 'Mobile Ready';
    const dev = m.device_info?.model || 'Device';
    const bat = m.battery?.level;
    return `${dev}${bat ? ' ' + bat + '%' : ''}`;
  });

  readonly mobileTooltip = computed(() => {
    const m = this.mobileStatus();
    if (!m || !m.connected) return 'Mobile Controller: ADB Ready on tcp:5037. Connect phone via USB or Wi-Fi to automate.';
    return `Connected Phone: ${m.device_info?.model || 'Android'} | Battery: ${m.battery?.level}% (${m.battery?.status})`;
  });

  readonly safety = this.stateService.safety;
  readonly isWorking = computed(() => this.stateService.isBusy() || this.safety().emergencyStopped);
  readonly systemStatusLabel = computed(() => {
    if (this.safety().emergencyStopped) return 'HALTED';
    if (this.stateService.isBusy()) return 'WORKING';
    return 'PRIMED';
  });

  // Reactive URL signal updated on every NavigationEnd
  readonly currentUrl = toSignal(
    this.router.events.pipe(
      filter((e) => e instanceof NavigationEnd),
      map(() => this.router.url)
    ),
    { initialValue: this.router.url }
  );

  readonly currentRouteTitle = computed(() => {
    const url = this.currentUrl() || this.router.url || '';
    if (url.startsWith('/home') || url === '/') return 'Era AI Sovereign HUD';
    if (url.startsWith('/core')) return '3D Arc Reactor Core';
    if (url.startsWith('/business')) return 'Sovereign Business & SBI';
    if (url.startsWith('/workspace')) return '3D Workspace Colony';
    if (url.startsWith('/live-console')) return 'Antigravity Live Console';
    if (url.startsWith('/meeting') || url.startsWith('/council')) return 'Sovereign Council Meeting';
    if (url.startsWith('/automation')) return 'Physical OS Automation';
    if (url.startsWith('/decision-pipeline')) return 'Decision Pipeline';
    if (url.startsWith('/intelligence')) return 'Neural & Intelligence';
    if (url.startsWith('/architecture')) return 'Architecture & Workflows';
    if (url.startsWith('/applications')) return 'Windows OS Applications';
    if (url.startsWith('/browser')) return 'AI Browser Automation';
    if (url.startsWith('/media-library')) return 'Multimodal Media Library';
    if (url.startsWith('/media')) return 'Media Studio';
    if (url.startsWith('/memory')) return 'Memory & Procedural RAG';
    if (url.startsWith('/tasks')) return 'Agentic Tasks';
    if (url.startsWith('/network')) return 'Agent Network';
    if (url.startsWith('/resources')) return 'Resource Governance';
    if (url.startsWith('/system')) return 'System Diagnostics';
    if (url.startsWith('/knowledge')) return 'Knowledge & Ontology';
    return 'CENTRAL INTELLIGENCE';
  });

  ngAfterViewInit(): void {
    const root = this.hostEl.nativeElement;
    if (!root) return;
    const ribbonButtons = root.querySelectorAll('.bar-nav-ribbon .ribbon-btn');
    if (ribbonButtons.length > 0) {
      this.animService.staggerEnter({
        targets: ribbonButtons,
        translateY: [-8, 0],
        opacity: [0, 1],
        scale: [0.95, 1],
        duration: 500,
        delay: 30
      });
    }
  }

  isActive(route: string): boolean {
    const url = this.currentUrl() || this.router.url || '';
    if (route === '/home') {
      return url === '/' || url === '/home' || url.startsWith('/home?');
    }
    return url.startsWith(route);
  }

  navigateTo(route: string, event?: MouseEvent): void {
    if (event?.currentTarget) {
      this.animService.tactileClick(event.currentTarget as HTMLElement);
    }
    this.closeMobileNav();
    this.router.navigateByUrl(route);
  }

  private documentClickHandler = (event: MouseEvent) => {
    const target = event.target as HTMLElement;
    if (this.isLangDropdownOpen() && !target.closest('.lang-selector-wrapper')) {
      this.closeLangDropdown();
    }
    if (this.isMoreDropdownOpen() && !target.closest('.more-nav-dropdown-wrapper')) {
      this.closeMoreDropdown();
    }
  };

  private documentKeydownHandler = (event: KeyboardEvent) => {
    if (event.key === 'Escape') {
      if (this.isThemeDrawerOpen()) this.closeThemeDrawer();
      if (this.isMobileNavOpen()) this.closeMobileNav();
      if (this.isLangDropdownOpen()) this.closeLangDropdown();
      if (this.isMoreDropdownOpen()) this.closeMoreDropdown();
    }
  };

  ngOnInit(): void {
    this.fetchMobileStatus();
    this.mobilePollInterval = setInterval(() => this.fetchMobileStatus(), 8000);
    this.mediaService.fetchVault().subscribe({ error: () => {} });
    if (typeof document !== 'undefined') {
      document.addEventListener('click', this.documentClickHandler);
      document.addEventListener('keydown', this.documentKeydownHandler);
    }
  }

  ngOnDestroy(): void {
    if (this.mobilePollInterval) {
      clearInterval(this.mobilePollInterval);
      this.mobilePollInterval = null;
    }
    if (typeof document !== 'undefined') {
      document.removeEventListener('click', this.documentClickHandler);
      document.removeEventListener('keydown', this.documentKeydownHandler);
    }
  }

  private async fetchMobileStatus(): Promise<void> {
    try {
      const res = await this.agentApi.getMobileStatus();
      if (res && res.data) {
        this.mobileStatus.set(res.data);
      }
    } catch {
      // Retain previous status
    }
  }

  handleAvatarFallback(e: Event): void {
    (e.target as HTMLImageElement).src =
      'data:image/svg+xml;utf8,<svg xmlns="http://www.w3.org/2000/svg" width="30" height="30"><rect width="100%" height="100%" fill="%2300f0ff"/><text x="50%" y="55%" fill="%23000" font-size="12" font-family="sans-serif" font-weight="bold" dominant-baseline="middle" text-anchor="middle">AR</text></svg>';
  }

  // Theme Side Drawer Controls
  cycleTheme(event?: MouseEvent): void {
    this.toggleThemeDrawer(event);
  }

  toggleThemeDrawer(event?: MouseEvent): void {
    if (event) {
      event.stopPropagation();
      if (event.currentTarget) {
        this.animService.tactileClick(event.currentTarget as HTMLElement);
      }
    }
    this.isThemeDrawerOpen.update((v) => !v);
  }

  closeThemeDrawer(): void {
    this.isThemeDrawerOpen.set(false);
  }

  readonly accentSwatches: readonly string[] = [
    '#f43c50', // Crimson Sakura (Default Wallpaper)
    '#ff5c6e', // Radiant Rose
    '#8fa694', // Celadon Sage (Wallpaper Water)
    '#34d399', // Spring Emerald
    '#e5a855', // Bamboo Gold
    '#38bdf8', // Sky Mist
    '#c084fc', // Kyoto Lavender
    '#00f0ff', // Cyber Cyan
    '#2563eb', // Royal Blue
    '#f59e0b'  // Amber Sunset
  ];

  selectThemePreset(presetId: string, event?: MouseEvent): void {
    if (event?.currentTarget) {
      this.animService.tactileClick(event.currentTarget as HTMLElement);
    }
    this.themeService.setPreset(presetId);
  }

  selectThemeMode(mode: 'crimson' | 'light' | 'dark' | 'warm' | 'cyber'): void {
    this.themeService.setMode(mode);
  }

  selectAccentColor(color: string): void {
    this.themeService.setLiveAccentColor(color);
  }

  setGlowMode(mode: 'SOFT' | 'VIVID' | 'MINIMAL'): void {
    this.themeService.setGlowMode(mode);
  }

  setContrastMode(mode: 'NORMAL' | 'HIGH'): void {
    this.themeService.setContrastMode(mode);
  }

  setDensityMode(mode: 'COMPACT' | 'BALANCED' | 'RELAXED'): void {
    this.themeService.setDensityMode(mode);
  }

  resetThemeToDefault(): void {
    this.themeService.resetToDefault();
  }

  // Mobile Navigation Sheet Controls
  toggleMobileNav(): void {
    this.isMobileNavOpen.update((v) => !v);
  }

  closeMobileNav(): void {
    this.isMobileNavOpen.set(false);
  }

  setMode(mode: UserExperienceMode): void {
    this.stateService.setUserMode(mode);
  }

  openMobileHub(): void {
    this.mobileHub?.open();
  }

  openVoiceCenter(): void {
    this.voiceCenter?.open();
  }

  toggleAlexaMode(): void {
    this.speechVoice.toggleAlexaMode((spokenText: string) => {
      if (spokenText && spokenText.trim()) {
        this.agentCommand.submitCommand(spokenText, 'VOICE');
      }
    });
  }

  toggleVoiceAudio(): void {
    this.speechVoice.toggleMute();
  }

  openConsentModal(): void {
    // Reactive modal automatically bound to safety().consentPending
  }

  // Universal Multilingual Selector
  readonly isLangDropdownOpen = signal<boolean>(false);

  toggleLangDropdown(event?: MouseEvent): void {
    if (event) event.stopPropagation();
    this.isLangDropdownOpen.update((v) => !v);
  }

  closeLangDropdown(): void {
    this.isLangDropdownOpen.set(false);
  }

  selectLanguage(lang: AppLanguage, event?: MouseEvent): void {
    if (event) {
      event.stopPropagation();
      if (event.currentTarget) {
        this.animService.tactileClick(event.currentTarget as HTMLElement);
      }
    }
    this.speechVoice.setLanguage(lang);
    this.isLangDropdownOpen.set(false);
  }

  getLanguageLabel(lang: AppLanguage): string {
    const map: Record<AppLanguage, string> = {
      auto: 'Auto Detect',
      en: 'English (UK/US)',
      te: 'తెలుగు (Telugu)',
      hi: 'हिंदी (Hindi)',
      ta: 'தமிழ் (Tamil)'
    };
    return map[lang] || 'Auto Detect';
  }

  getLanguageShort(lang: AppLanguage): string {
    return lang.toUpperCase();
  }

  getLanguageFlag(lang: AppLanguage): string {
    const map: Record<AppLanguage, string> = {
      auto: '🌐',
      en: '🇬🇧',
      te: '🇮🇳',
      hi: '🇮🇳',
      ta: '🇮🇳'
    };
    return map[lang] || '🌐';
  }
}
