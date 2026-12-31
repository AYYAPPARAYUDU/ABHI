import { Injectable, signal, computed } from '@angular/core';
import { Router } from '@angular/router';
import { HttpClient } from '@angular/common/http';
import { User } from '../models/interfaces';
import { environment } from '../../../../environments/environment';
import { firstValueFrom } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class AuthService {
  private currentUser = signal<User | null>(null);
  isAuthenticated = computed(() => !!this.currentUser());
  user = computed(() => this.currentUser());

  private apiUrl = environment.apiUrl;

  constructor(private router: Router, private http: HttpClient) {
    this.loadUser();
  }

  private loadUser(): void {
    const token = localStorage.getItem('ag_token');
    const stored = localStorage.getItem('ag_user');

    if (token && stored) {
      try {
        this.currentUser.set(JSON.parse(stored));
        // Verify token is still valid
        this.verifyToken();
      } catch {
        this.clearSession();
      }
    } else if (!token) {
      // Set demo user for development
      this.setDemoUser();
    }
  }

  private async verifyToken(): Promise<void> {
    try {
      const resp: any = await firstValueFrom(
        this.http.get(`${this.apiUrl}/auth/user`)
      );
      if (resp?.success && resp?.user) {
        this.setUser(resp.user);
      }
    } catch {
      // Token invalid — keep demo user for now
    }
  }

  private setDemoUser(): void {
    const demoUser: User = {
      _id: 'demo-1',
      email: 'abhi@blast5.com',
      displayName: 'ABHI — BLAST',
      avatarUrl: '',
      googleId: 'demo-google-id',
      createdAt: new Date().toISOString(),
      updatedAt: new Date().toISOString()
    };
    this.currentUser.set(demoUser);
    localStorage.setItem('ag_user', JSON.stringify(demoUser));
  }

  // ═══════════════════════════════════════════════════════
  // GOOGLE OAUTH
  // ═══════════════════════════════════════════════════════

  async connectGoogle(): Promise<void> {
    try {
      const resp: any = await firstValueFrom(
        this.http.get(`${this.apiUrl}/auth/google`)
      );
      if (resp?.url) {
        window.location.href = resp.url;
      }
    } catch (e) {
      console.error('Google auth error:', e);
    }
  }

  async handleGoogleCallback(token: string): Promise<void> {
    localStorage.setItem('ag_token', token);
    await this.verifyToken();
    this.router.navigate(['/dashboard']);
  }

  // ═══════════════════════════════════════════════════════
  // FACE / FINGERPRINT (WebAuthn)
  // ═══════════════════════════════════════════════════════

  async registerBiometric(): Promise<boolean> {
    try {
      // 1. Get challenge from server
      const challengeResp: any = await firstValueFrom(
        this.http.get(`${this.apiUrl}/auth/biometric/challenge`)
      );

      // 2. Create credential using WebAuthn API
      const credential = await navigator.credentials.create({
        publicKey: {
          challenge: Uint8Array.from(atob(challengeResp.challenge), c => c.charCodeAt(0)),
          rp: { name: 'Blast AI', id: window.location.hostname },
          user: {
            id: Uint8Array.from(this.currentUser()?.email || 'user', c => c.charCodeAt(0)),
            name: this.currentUser()?.email || 'user',
            displayName: this.currentUser()?.displayName || 'User'
          },
          pubKeyCredParams: [
            { type: 'public-key', alg: -7 },   // ES256
            { type: 'public-key', alg: -257 }   // RS256
          ],
          authenticatorSelection: {
            authenticatorAttachment: 'platform', // Use device biometric
            userVerification: 'required'
          },
          timeout: 60000
        }
      }) as PublicKeyCredential;

      if (!credential) return false;

      const response = credential.response as AuthenticatorAttestationResponse;

      // 3. Send to server
      const registerResp: any = await firstValueFrom(
        this.http.post(`${this.apiUrl}/auth/biometric/register`, {
          email: this.currentUser()?.email,
          credential_id: credential.id,
          public_key: btoa(String.fromCharCode(...new Uint8Array(response.getPublicKey()!))),
          attestation: btoa(String.fromCharCode(...new Uint8Array(response.attestationObject)))
        })
      );

      return registerResp?.success || false;
    } catch (e) {
      console.error('Biometric registration error:', e);
      return false;
    }
  }

  async loginWithBiometric(): Promise<boolean> {
    try {
      const challengeResp: any = await firstValueFrom(
        this.http.get(`${this.apiUrl}/auth/biometric/challenge`)
      );

      const assertion = await navigator.credentials.get({
        publicKey: {
          challenge: Uint8Array.from(atob(challengeResp.challenge), c => c.charCodeAt(0)),
          rpId: window.location.hostname,
          userVerification: 'required',
          timeout: 60000
        }
      }) as PublicKeyCredential;

      if (!assertion) return false;

      const response = assertion.response as AuthenticatorAssertionResponse;

      const authResp: any = await firstValueFrom(
        this.http.post(`${this.apiUrl}/auth/biometric/authenticate`, {
          credential_id: assertion.id,
          authenticator_data: btoa(String.fromCharCode(...new Uint8Array(response.authenticatorData))),
          client_data_json: btoa(String.fromCharCode(...new Uint8Array(response.clientDataJSON))),
          signature: btoa(String.fromCharCode(...new Uint8Array(response.signature)))
        })
      );

      if (authResp?.success && authResp?.access_token) {
        this.handleLoginResponse(authResp);
        return true;
      }
      return false;
    } catch (e) {
      console.error('Biometric login error:', e);
      return false;
    }
  }

  // ═══════════════════════════════════════════════════════
  // VOICE ACTIVATION AUTH
  // ═══════════════════════════════════════════════════════

  async enrollVoice(): Promise<boolean> {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mediaRecorder = new MediaRecorder(stream);
      const chunks: Blob[] = [];

      return new Promise<boolean>((resolve) => {
        mediaRecorder.ondataavailable = (e) => chunks.push(e.data);
        mediaRecorder.onstop = async () => {
          stream.getTracks().forEach(t => t.stop());
          const blob = new Blob(chunks, { type: 'audio/wav' });
          const reader = new FileReader();
          reader.onloadend = async () => {
            const base64 = (reader.result as string).split(',')[1];
            try {
              const resp: any = await firstValueFrom(
                this.http.post(`${this.apiUrl}/auth/voice/enroll`, {
                  email: this.currentUser()?.email,
                  voice_sample_base64: base64
                })
              );
              resolve(resp?.success || false);
            } catch {
              resolve(false);
            }
          };
          reader.readAsDataURL(blob);
        };

        mediaRecorder.start();
        // Record for 3 seconds
        setTimeout(() => mediaRecorder.stop(), 3000);
      });
    } catch (e) {
      console.error('Voice enrollment error:', e);
      return false;
    }
  }

  async loginWithVoice(): Promise<boolean> {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mediaRecorder = new MediaRecorder(stream);
      const chunks: Blob[] = [];

      return new Promise<boolean>((resolve) => {
        mediaRecorder.ondataavailable = (e) => chunks.push(e.data);
        mediaRecorder.onstop = async () => {
          stream.getTracks().forEach(t => t.stop());
          const blob = new Blob(chunks, { type: 'audio/wav' });
          const reader = new FileReader();
          reader.onloadend = async () => {
            const base64 = (reader.result as string).split(',')[1];
            try {
              const resp: any = await firstValueFrom(
                this.http.post(`${this.apiUrl}/auth/voice/authenticate`, {
                  email: this.currentUser()?.email || '',
                  voice_sample_base64: base64
                })
              );
              if (resp?.success && resp?.access_token) {
                this.handleLoginResponse(resp);
                resolve(true);
              } else {
                resolve(false);
              }
            } catch {
              resolve(false);
            }
          };
          reader.readAsDataURL(blob);
        };

        mediaRecorder.start();
        setTimeout(() => mediaRecorder.stop(), 3000);
      });
    } catch (e) {
      console.error('Voice login error:', e);
      return false;
    }
  }

  // ═══════════════════════════════════════════════════════
  // SESSION MANAGEMENT
  // ═══════════════════════════════════════════════════════

  private handleLoginResponse(resp: any): void {
    if (resp.access_token) {
      localStorage.setItem('ag_token', resp.access_token);
    }
    if (resp.user) {
      this.setUser(resp.user);
    }
  }

  private setUser(user: any): void {
    const mappedUser: User = {
      _id: user.id || user._id || '',
      email: user.email || '',
      displayName: user.display_name || user.displayName || '',
      avatarUrl: user.avatar_url || user.avatarUrl || '',
      googleId: user.google_id || user.googleId || '',
      createdAt: user.created_at || user.createdAt || '',
      updatedAt: user.updated_at || user.updatedAt || ''
    };
    this.currentUser.set(mappedUser);
    localStorage.setItem('ag_user', JSON.stringify(mappedUser));
  }

  logout(): void {
    this.clearSession();
    this.router.navigate(['/auth/login']);
  }

  private clearSession(): void {
    this.currentUser.set(null);
    localStorage.removeItem('ag_token');
    localStorage.removeItem('ag_user');
  }

  getUser(): User | null {
    return this.currentUser();
  }

  getToken(): string | null {
    return localStorage.getItem('ag_token');
  }
}
