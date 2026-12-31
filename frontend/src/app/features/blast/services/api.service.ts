import { Injectable, signal } from '@angular/core';
import { HttpClient, HttpParams, HttpErrorResponse } from '@angular/common/http';
import { Observable, throwError, timer } from 'rxjs';
import { catchError, retry, finalize } from 'rxjs/operators';
import { environment } from '../../../../environments/environment';

@Injectable({ providedIn: 'root' })
export class ApiService {
  private baseUrl = environment.apiUrl;

  /** Global loading state — components can subscribe to show spinners */
  isLoading = signal(false);
  private activeRequests = 0;

  constructor(private http: HttpClient) {}

  get<T>(endpoint: string, params?: any): Observable<T> {
    this.startLoading();
    let httpParams = new HttpParams();
    if (params) {
      Object.keys(params).forEach(key => {
        if (params[key] !== null && params[key] !== undefined) {
          httpParams = httpParams.set(key, params[key]);
        }
      });
    }
    return this.http.get<T>(`${this.baseUrl}${endpoint}`, { params: httpParams }).pipe(
      retry({ count: 2, delay: (error, retryCount) => {
        // Only retry on 5xx server errors or network failures
        if (error.status >= 500 || error.status === 0) {
          return timer(1000 * retryCount); // Exponential backoff
        }
        return throwError(() => error);
      }}),
      catchError(err => this.handleError(err)),
      finalize(() => this.stopLoading())
    );
  }

  post<T>(endpoint: string, body: any): Observable<T> {
    this.startLoading();
    return this.http.post<T>(`${this.baseUrl}${endpoint}`, body).pipe(
      retry({ count: 1, delay: (error) => {
        if (error.status >= 500 || error.status === 0) return timer(1000);
        return throwError(() => error);
      }}),
      catchError(err => this.handleError(err)),
      finalize(() => this.stopLoading())
    );
  }

  put<T>(endpoint: string, body: any): Observable<T> {
    this.startLoading();
    return this.http.put<T>(`${this.baseUrl}${endpoint}`, body).pipe(
      catchError(err => this.handleError(err)),
      finalize(() => this.stopLoading())
    );
  }

  delete<T>(endpoint: string): Observable<T> {
    this.startLoading();
    return this.http.delete<T>(`${this.baseUrl}${endpoint}`).pipe(
      catchError(err => this.handleError(err)),
      finalize(() => this.stopLoading())
    );
  }

  private startLoading(): void {
    this.activeRequests++;
    this.isLoading.set(true);
  }

  private stopLoading(): void {
    this.activeRequests--;
    if (this.activeRequests <= 0) {
      this.activeRequests = 0;
      this.isLoading.set(false);
    }
  }

  private handleError(error: HttpErrorResponse): Observable<never> {
    let message = 'An unexpected error occurred';

    if (error.status === 0) {
      message = '⚠️ Network error — backend may be offline';
      console.error('[Blast] Network error:', error.message);
    } else if (error.status === 401) {
      message = '🔒 Session expired. Please log in again.';
      // Auth interceptor handles the redirect
    } else if (error.status === 403) {
      message = '🚫 Access denied. You don\'t have permission.';
    } else if (error.status === 429) {
      message = '⏳ Too many requests. Please wait a moment.';
    } else if (error.status >= 500) {
      message = '💥 Server error. Our team has been notified.';
      console.error('[Blast] Server error:', error.status, error.message);
    } else if (error.error?.message) {
      message = error.error.message;
    }

    // Show a toast-style notification in console (frontend can hook into this)
    console.warn(`[Blast API] ${error.status}: ${message}`);

    return throwError(() => ({ ...error, userMessage: message }));
  }
}
