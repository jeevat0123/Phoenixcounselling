import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { Harness, ME, UNAUTHORIZED, setUp } from '../testing';
import { readCookie } from './api.interceptor';
import { AuthStore } from './auth.store';

describe('apiInterceptor', () => {
  let harness: Harness;
  let http: HttpClient;

  beforeEach(() => {
    harness = setUp();
    http = TestBed.inject(HttpClient);
    document.cookie = 'phoenix_csrf=token-1; path=/';
  });

  afterEach(() => {
    document.cookie = 'phoenix_csrf=; path=/; max-age=0';
    harness.server.verify();
  });

  it('sends the CSRF header on changes, read afresh each time', () => {
    for (const method of ['POST', 'PUT', 'PATCH', 'DELETE']) {
      http.request(method, '/api/thing').subscribe();
      const request = harness.server.expectOne('/api/thing').request;
      expect(request.headers.get('X-CSRF-Token')).toBe('token-1');
      expect(request.withCredentials).toBeTrue();
    }
    document.cookie = 'phoenix_csrf=token-2; path=/';
    http.post('/api/thing', {}).subscribe();
    expect(harness.server.expectOne('/api/thing').request.headers.get('X-CSRF-Token')).toBe(
      'token-2',
    );
  });

  it('sends no CSRF header when only reading, or to other addresses', () => {
    http.get('/api/thing').subscribe();
    expect(harness.server.expectOne('/api/thing').request.headers.has('X-CSRF-Token')).toBeFalse();
    http.post('https://elsewhere.example/api/', {}).subscribe();
    const outside = harness.server.expectOne('https://elsewhere.example/api/').request;
    expect(outside.headers.has('X-CSRF-Token')).toBeFalse();
    expect(outside.withCredentials).toBeFalse();
  });

  it('returns to sign-in and forgets the account when the session has ended', () => {
    const auth = TestBed.inject(AuthStore);
    auth.me.set(ME);
    http.get('/api/clients').subscribe({ error: () => undefined });
    harness.server.expectOne('/api/clients').flush({ detail: 'Sign in required.' }, UNAUTHORIZED);
    expect(auth.me()).toBeNull();
    expect(harness.navigations).toEqual(['/admin/login']);
  });

  it('leaves a wrong password or code to the screen', () => {
    http.post('/api/auth/mfa/verify', {}).subscribe({ error: () => undefined });
    harness.server
      .expectOne('/api/auth/mfa/verify')
      .flush({ detail: 'That code is not valid.' }, UNAUTHORIZED);
    expect(harness.navigations).toEqual([]);
  });

  it('passes a conflict on to the caller', () => {
    let seen: HttpErrorResponse | undefined;
    http.put('/api/sessions/1/note', {}).subscribe({ error: (error) => (seen = error) });
    harness.server
      .expectOne('/api/sessions/1/note')
      .flush({ detail: 'Changed.' }, { status: 409, statusText: 'Conflict' });
    expect(seen?.status).toBe(409);
    expect(harness.navigations).toEqual([]);
  });

  it('finds one cookie among several', () => {
    expect(readCookie('a=1; phoenix_csrf=x%3D; b=2', 'phoenix_csrf')).toBe('x=');
    expect(readCookie('not_phoenix_csrf=1', 'phoenix_csrf')).toBeNull();
  });
});
