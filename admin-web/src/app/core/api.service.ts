import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { ItemList, LoginResult, Me, TrustedDevice } from './models';

@Injectable({ providedIn: 'root' })
export class ApiService {
  private readonly http = inject(HttpClient);

  login(email: string, password: string): Observable<LoginResult> {
    return this.http.post<LoginResult>('/api/auth/login', { email, password });
  }

  verifyCode(code: string, trustDevice: boolean): Observable<void> {
    return this.http.post<void>('/api/auth/mfa/verify', { code, trust_device: trustDevice });
  }

  startSetup(): Observable<{ otpauth_uri: string }> {
    return this.http.post<{ otpauth_uri: string }>('/api/auth/mfa/setup', {});
  }

  confirmSetup(code: string): Observable<{ recovery_codes: string[] }> {
    return this.http.post<{ recovery_codes: string[] }>('/api/auth/mfa/confirm', { code });
  }

  me(): Observable<Me> {
    return this.http.get<Me>('/api/auth/me');
  }

  logout(): Observable<void> {
    return this.http.post<void>('/api/auth/logout', {});
  }

  devices(): Observable<ItemList<TrustedDevice>> {
    return this.http.get<ItemList<TrustedDevice>>('/api/auth/devices');
  }

  removeDevice(id: string): Observable<void> {
    return this.http.delete<void>(`/api/auth/devices/${encodeURIComponent(id)}`);
  }

  changePassword(currentPassword: string, newPassword: string): Observable<void> {
    return this.http.post<void>('/api/auth/password', {
      current_password: currentPassword,
      new_password: newPassword,
    });
  }
}
