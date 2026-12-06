import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import {
  Account,
  AccountChange,
  AccountInput,
  Addendum,
  AuditEntry,
  AuditQuery,
  Client,
  ClientInput,
  ClientQuery,
  ClientRow,
  ItemList,
  LoginResult,
  Me,
  NoteText,
  SessionInput,
  SessionNote,
  TherapySession,
  Today,
  TrustedDevice,
} from './models';

/** The query parameters that have a value. */
function given(query: object): HttpParams {
  let params = new HttpParams();
  for (const [name, value] of Object.entries(query)) {
    if (value !== undefined && value !== '') {
      params = params.set(name, String(value));
    }
  }
  return params;
}

@Injectable()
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

  today(): Observable<Today> {
    return this.http.get<Today>('/api/dashboard/today');
  }

  clients(query: ClientQuery): Observable<ItemList<ClientRow>> {
    return this.http.get<ItemList<ClientRow>>('/api/clients', { params: given(query) });
  }

  client(id: string): Observable<Client> {
    return this.http.get<Client>(this.clientUrl(id));
  }

  createClient(data: ClientInput): Observable<Client> {
    return this.http.post<Client>('/api/clients', data);
  }

  updateClient(id: string, changes: ClientInput): Observable<Client> {
    return this.http.patch<Client>(this.clientUrl(id), changes);
  }

  closeClient(id: string, reason: string): Observable<Client> {
    return this.http.post<Client>(`${this.clientUrl(id)}/close`, { reason });
  }

  reopenClient(id: string): Observable<Client> {
    return this.http.post<Client>(`${this.clientUrl(id)}/reopen`, {});
  }

  sessions(clientId: string, page = 1): Observable<ItemList<TherapySession>> {
    return this.http.get<ItemList<TherapySession>>(`${this.clientUrl(clientId)}/sessions`, {
      params: { page, page_size: 25 },
    });
  }

  session(id: string): Observable<TherapySession> {
    return this.http.get<TherapySession>(this.sessionUrl(id));
  }

  createSession(clientId: string, data: SessionInput): Observable<TherapySession> {
    return this.http.post<TherapySession>(`${this.clientUrl(clientId)}/sessions`, data);
  }

  updateSession(id: string, changes: SessionInput): Observable<TherapySession> {
    return this.http.patch<TherapySession>(this.sessionUrl(id), changes);
  }

  note(sessionId: string): Observable<SessionNote> {
    return this.http.get<SessionNote>(`${this.sessionUrl(sessionId)}/note`);
  }

  saveNote(sessionId: string, text: NoteText & { version: number }): Observable<SessionNote> {
    return this.http.put<SessionNote>(`${this.sessionUrl(sessionId)}/note`, text);
  }

  signNote(sessionId: string, version: number): Observable<SessionNote> {
    return this.http.post<SessionNote>(`${this.sessionUrl(sessionId)}/note/sign`, { version });
  }

  addAddendum(sessionId: string, body: string): Observable<Addendum> {
    return this.http.post<Addendum>(`${this.sessionUrl(sessionId)}/note/addenda`, { body });
  }

  accounts(): Observable<ItemList<Account>> {
    return this.http.get<ItemList<Account>>('/api/admin/users', { params: { page_size: 100 } });
  }

  createAccount(data: AccountInput): Observable<{ user: Account; temporary_password: string }> {
    return this.http.post<{ user: Account; temporary_password: string }>('/api/admin/users', data);
  }

  changeAccount(id: string, change: AccountChange): Observable<Account> {
    return this.http.patch<Account>(`/api/admin/users/${encodeURIComponent(id)}`, change);
  }

  accessLog(query: AuditQuery): Observable<ItemList<AuditEntry>> {
    return this.http.get<ItemList<AuditEntry>>('/api/admin/audit', { params: given(query) });
  }

  private sessionUrl(id: string): string {
    return `/api/sessions/${encodeURIComponent(id)}`;
  }

  private clientUrl(id: string): string {
    return `/api/clients/${encodeURIComponent(id)}`;
  }
}
