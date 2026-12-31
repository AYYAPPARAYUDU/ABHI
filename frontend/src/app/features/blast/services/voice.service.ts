import { Injectable, signal, NgZone } from '@angular/core';
import { Router } from '@angular/router';
import { HttpClient } from '@angular/common/http';
import { VoiceCommand } from '../models/interfaces';
import { environment } from '../../../../environments/environment';

@Injectable({ providedIn: 'root' })
export class VoiceService {
  // State signals
  isListening = signal(false);
  isAwake = signal(true);
  isProcessing = signal(false);
  lastCommand = signal<VoiceCommand | null>(null);
  commandHistory = signal<VoiceCommand[]>(this.getMockHistory());
  transcript = signal<string>('');
  interimTranscript = signal<string>('');
  confidenceLevel = signal<number>(0);
  micPermission = signal<'granted' | 'denied' | 'prompt'>('prompt');
  voiceAmplitude = signal<number>(0);
  recognitionStatus = signal<'idle' | 'listening' | 'processing' | 'error'>('idle');
  commandCount = signal<number>(12);
  sessionDuration = signal<string>('0:00');

  private recognition: any;
  private synth: SpeechSynthesis;
  private sessionStart = Date.now();
  private sessionTimer: any;
  private amplitudeInterval: any;
  private autoRestartTimeout: any;

  constructor(private router: Router, private ngZone: NgZone, private http: HttpClient) {
    this.synth = window.speechSynthesis;
    this.initRecognition();
    this.startSessionTimer();
    this.autoStart();
  }

  private getMockHistory(): VoiceCommand[] {
    return [
      { text: 'Krishna, show today analytics', action: 'NAVIGATE_ANALYTICS', targetChannel: 'BLAST', message: 'Opening Analytics Lab...', timestamp: new Date(Date.now() - 300000).toISOString(), confidence: 0.95, executionStatus: 'success' },
      { text: 'Krishna, generate tomorrow video', action: 'GENERATE_VIDEO', targetChannel: 'BLAST', message: 'Starting video generation pipeline...', timestamp: new Date(Date.now() - 600000).toISOString(), confidence: 0.88, executionStatus: 'success' },
      { text: 'Krishna, show earnings', action: 'NAVIGATE_EARNINGS', targetChannel: 'BLAST', message: 'Opening Earnings Dashboard...', timestamp: new Date(Date.now() - 900000).toISOString(), confidence: 0.92, executionStatus: 'success' }
    ];
  }

  private initRecognition(): void {
    const SpeechRecognition = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRecognition) {
      console.warn('Web Speech API not supported');
      this.recognitionStatus.set('error');
      return;
    }

    this.recognition = new SpeechRecognition();
    this.recognition.continuous = true;
    this.recognition.interimResults = true;
    this.recognition.lang = 'en-IN';
    this.recognition.maxAlternatives = 3;

    this.recognition.onstart = () => {
      this.ngZone.run(() => {
        this.isListening.set(true);
        this.recognitionStatus.set('listening');
        this.transcript.set('Listening for "Krishna"...');
        this.startAmplitudeSimulation();
      });
    };

    this.recognition.onresult = (event: any) => {
      this.ngZone.run(() => {
        let interim = '';
        let final = '';
        for (let i = event.resultIndex; i < event.results.length; i++) {
          const t = event.results[i][0].transcript;
          if (event.results[i].isFinal) {
            final += t;
            this.confidenceLevel.set(Math.round(event.results[i][0].confidence * 100));
          } else {
            interim += t;
          }
        }
        this.interimTranscript.set(interim);
        if (final) {
          this.processTranscript(final.trim(), event.results[event.results.length - 1][0].confidence);
        }
      });
    };

    this.recognition.onerror = (event: any) => {
      this.ngZone.run(() => {
        if (event.error === 'no-speech' || event.error === 'aborted') {
          // Auto-restart on no-speech
          this.scheduleRestart();
          return;
        }
        if (event.error === 'not-allowed') {
          this.micPermission.set('denied');
          this.recognitionStatus.set('error');
          this.transcript.set('Microphone permission denied. Please allow mic access.');
          return;
        }
        console.warn('Speech recognition error:', event.error);
        this.scheduleRestart();
      });
    };

    this.recognition.onend = () => {
      this.ngZone.run(() => {
        this.stopAmplitudeSimulation();
        if (this.isAwake()) {
          this.scheduleRestart();
        } else {
          this.isListening.set(false);
          this.recognitionStatus.set('idle');
        }
      });
    };
  }

  private scheduleRestart(): void {
    if (this.autoRestartTimeout) clearTimeout(this.autoRestartTimeout);
    this.autoRestartTimeout = setTimeout(() => {
      if (this.isAwake() && !this.isListening()) {
        this.startListening();
      }
    }, 500);
  }

  private autoStart(): void {
    // Auto-start listening after a brief delay to let the app initialize
    setTimeout(() => {
      if (this.isAwake()) {
        this.startListening();
        this.requestNotificationPermission();
      }
    }, 1500);
  }

  startListening(): void {
    if (!this.recognition) return;
    try {
      this.recognition.start();
      this.micPermission.set('granted');
    } catch (e) {
      // Already started, ignore
    }
  }

  stopListening(): void {
    if (!this.recognition) return;
    try {
      this.recognition.stop();
    } catch (e) {}
    this.isListening.set(false);
    this.recognitionStatus.set('idle');
    this.stopAmplitudeSimulation();
  }

  private processTranscript(text: string, confidence: number): void {
    const lower = text.toLowerCase().trim();

    // Check for wake word "krishna"
    if (!lower.includes('krishna') && !lower.includes('krishana') && !lower.includes('cristna')) {
      // Not a command, just ambient speech
      this.transcript.set(`Heard: "${text}" — Say "Krishna" to give a command`);
      return;
    }

    this.isProcessing.set(true);
    this.recognitionStatus.set('processing');
    this.transcript.set(`Processing: "${text}"`);

    // Call backend API (Gemini LLM)
    this.http.post<any>(`${environment.apiUrl}/voice/command`, { text }).subscribe({
      next: (res) => {
        if (res.success && res.data) {
          const action = res.data.action;
          const message = res.data.message;

          // Optional UI navigation based on LLM intent
          this.executeAction(action);

          const cmd: VoiceCommand = {
            text: text,
            action: action,
            targetChannel: res.data.targetChannel || 'BLAST',
            message: message,
            timestamp: new Date().toISOString(),
            confidence: Math.round(confidence * 100) / 100,
            executionStatus: 'success'
          };

          this.lastCommand.set(cmd);
          this.commandHistory.update(h => [cmd, ...h.slice(0, 49)]);
          this.commandCount.update(c => c + 1);
          this.transcript.set(`✅ ${message}`);

          // Speak the response (Try audioUrl first, fallback to browser synth)
          if (res.data.audioUrl) {
            this.playAudio(res.data.audioUrl);
          } else {
            this.speak(message);
          }

          // Send OS notification
          this.sendNotification('Krishna — Agent Response', message);
        } else {
          this.handleError(text, confidence);
        }
        this.resetAfterProcessing();
      },
      error: (err) => {
        console.error('Voice command error:', err);
        this.handleError(text, confidence);
        this.resetAfterProcessing();
      }
    });
  }

  private handleError(text: string, confidence: number) {
    const errorMsg = 'Failed to connect to my neural net.';
    const cmd: VoiceCommand = {
      text: text,
      action: 'ERROR',
      targetChannel: 'BLAST',
      message: errorMsg,
      timestamp: new Date().toISOString(),
      confidence: Math.round(confidence * 100) / 100,
      executionStatus: 'failed'
    };
    this.commandHistory.update(h => [cmd, ...h.slice(0, 49)]);
    this.transcript.set(`❌ ${errorMsg}`);
    this.speak(errorMsg);
  }

  private resetAfterProcessing() {
    setTimeout(() => {
      this.isProcessing.set(false);
      this.recognitionStatus.set('listening');
      this.transcript.set('Listening for "Krishna"...');
    }, 3000);
  }

  private executeAction(action: string): void {
    switch (action) {
      case 'SHOW_ANALYTICS':
      case 'NAVIGATE_ANALYTICS':
        this.router.navigate(['/analytics']);
        break;
      case 'NAVIGATE_DASHBOARD':
        this.router.navigate(['/dashboard']);
        break;
      case 'NAVIGATE_EARNINGS':
        this.router.navigate(['/earnings']);
        break;
      case 'NAVIGATE_CONTENT':
        this.router.navigate(['/content-studio']);
        break;
      case 'NAVIGATE_AUTOMATION':
        this.router.navigate(['/automation']);
        break;
      case 'NAVIGATE_SETTINGS':
        this.router.navigate(['/settings']);
        break;
      case 'NAVIGATE_VOICE':
        this.router.navigate(['/voice-agent']);
        break;
      case 'SLEEP':
        this.isAwake.set(false);
        this.stopListening();
        break;
      case 'WAKE':
        this.isAwake.set(true);
        this.startListening();
        break;
    }
  }

  // Text-to-Speech
  speak(text: string): void {
    if (!this.synth) return;
    this.synth.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = 'en-IN';
    utterance.rate = 1.0;
    utterance.pitch = 1.0;
    utterance.volume = 0.8;
    // Try to use an Indian English voice
    const voices = this.synth.getVoices();
    const indianVoice = voices.find(v => v.lang.includes('en-IN')) || voices.find(v => v.lang.includes('en'));
    if (indianVoice) utterance.voice = indianVoice;
    this.synth.speak(utterance);
  }

  // Play audio from URL
  private playAudio(url: string): void {
    const audio = new Audio(url);
    audio.play().catch(err => {
      console.error('Audio playback failed:', err);
      // Fallback to browser synth if audio fails
      this.speak(this.lastCommand()?.message || '');
    });
  }

  // OS Notifications
  private requestNotificationPermission(): void {
    if ('Notification' in window && Notification.permission === 'default') {
      Notification.requestPermission();
    }
  }

  private sendNotification(title: string, body: string): void {
    if ('Notification' in window && Notification.permission === 'granted') {
      new Notification(title, {
        body,
        icon: 'assets/icons/icon-192.png',
        badge: 'assets/icons/icon-72.png',
        tag: 'krishna-command'
      } as NotificationOptions);
    }
  }

  // Voice amplitude simulation for visualizer
  private startAmplitudeSimulation(): void {
    this.amplitudeInterval = setInterval(() => {
      this.ngZone.run(() => {
        this.voiceAmplitude.set(this.isListening() ? Math.random() * 0.6 + 0.1 : 0);
      });
    }, 100);
  }

  private stopAmplitudeSimulation(): void {
    if (this.amplitudeInterval) {
      clearInterval(this.amplitudeInterval);
      this.voiceAmplitude.set(0);
    }
  }

  // Session timer
  private startSessionTimer(): void {
    this.sessionTimer = setInterval(() => {
      const elapsed = Math.floor((Date.now() - this.sessionStart) / 1000);
      const mins = Math.floor(elapsed / 60);
      const secs = elapsed % 60;
      this.sessionDuration.set(`${mins}:${secs.toString().padStart(2, '0')}`);
    }, 1000);
  }

  // Simulate command (text fallback)
  simulateCommand(text: string): void {
    this.processTranscript(text, 1.0);
  }

  // Toggle wake
  toggleWake(): void {
    if (this.isAwake()) {
      this.isAwake.set(false);
      this.stopListening();
      this.transcript.set('Agent sleeping. Say "Krishna wake up" to reactivate.');
    } else {
      this.isAwake.set(true);
      this.startListening();
      this.transcript.set('Agent is awake and listening!');
    }
  }

  // Toggle listening (kept for compatibility but agent auto-manages)
  toggleListening(): void {
    if (this.isListening()) {
      this.stopListening();
    } else {
      this.startListening();
    }
  }

  ngOnDestroy(): void {
    this.stopListening();
    if (this.sessionTimer) clearInterval(this.sessionTimer);
    if (this.autoRestartTimeout) clearTimeout(this.autoRestartTimeout);
  }
}
