import { Injectable, signal, OnDestroy } from '@angular/core';
import { environment } from '../../../../environments/environment';

export interface WsMessage {
  type: string;
  data: any;
  timestamp: string;
}

/**
 * WebSocket Service — Real-time analytics, pipeline status, and notifications.
 * Auto-reconnects on disconnect with exponential backoff.
 */
@Injectable({ providedIn: 'root' })
export class WebSocketService implements OnDestroy {
  private ws: WebSocket | null = null;
  private reconnectAttempts = 0;
  private maxReconnectAttempts = 10;
  private reconnectTimer: any;

  // Reactive signals for real-time data
  isConnected = signal(false);
  lastAnalytics = signal<any>(null);
  lastPipelineStatus = signal<any>(null);
  lastNotification = signal<any>(null);

  private listeners: Map<string, Function[]> = new Map();

  connect(): void {
    if (this.ws?.readyState === WebSocket.OPEN) return;

    const wsUrl = environment.wsUrl || 'ws://localhost:8000';
    try {
      this.ws = new WebSocket(`${wsUrl}/ws/analytics`);

      this.ws.onopen = () => {
        this.isConnected.set(true);
        this.reconnectAttempts = 0;
        console.log('[WS] ✅ Connected to Blast backend');
      };

      this.ws.onmessage = (event) => {
        try {
          const msg: WsMessage = JSON.parse(event.data);
          this.handleMessage(msg);
        } catch (e) {
          console.warn('[WS] Invalid message:', event.data);
        }
      };

      this.ws.onclose = () => {
        this.isConnected.set(false);
        console.log('[WS] Disconnected. Attempting reconnect...');
        this.scheduleReconnect();
      };

      this.ws.onerror = (error) => {
        console.error('[WS] Error:', error);
      };
    } catch (e) {
      console.error('[WS] Connection failed:', e);
      this.scheduleReconnect();
    }
  }

  private handleMessage(msg: WsMessage): void {
    switch (msg.type) {
      case 'analytics_update':
        this.lastAnalytics.set(msg.data);
        break;
      case 'pipeline_update':
        this.lastPipelineStatus.set(msg.data);
        break;
      case 'notification':
        this.lastNotification.set(msg.data);
        break;
    }

    // Notify listeners
    const handlers = this.listeners.get(msg.type) || [];
    handlers.forEach(fn => fn(msg.data));
  }

  on(type: string, callback: Function): void {
    if (!this.listeners.has(type)) {
      this.listeners.set(type, []);
    }
    this.listeners.get(type)!.push(callback);
  }

  private scheduleReconnect(): void {
    if (this.reconnectAttempts >= this.maxReconnectAttempts) {
      console.warn('[WS] Max reconnect attempts reached');
      return;
    }
    const delay = Math.min(1000 * Math.pow(2, this.reconnectAttempts), 30000);
    this.reconnectAttempts++;
    this.reconnectTimer = setTimeout(() => this.connect(), delay);
  }

  disconnect(): void {
    if (this.reconnectTimer) clearTimeout(this.reconnectTimer);
    if (this.ws) {
      this.ws.close();
      this.ws = null;
    }
    this.isConnected.set(false);
  }

  ngOnDestroy(): void {
    this.disconnect();
  }
}
