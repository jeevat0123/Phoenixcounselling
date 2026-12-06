import { TestBed } from '@angular/core/testing';
import { ActivatedRouteSnapshot, CanActivateFn, RouterStateSnapshot } from '@angular/router';
import { Observable, firstValueFrom, isObservable } from 'rxjs';
import { Harness, ME, UNAUTHORIZED, setUp } from '../testing';
import { AuthStore } from './auth.store';
import {
  adminGuard,
  pendingGuard,
  signedInGuard,
  signedOutGuard,
  temporaryPasswordGuard,
} from './guards';
import { Me } from './models';

describe('guards', () => {
  let harness: Harness;
  beforeEach(() => (harness = setUp()));

  /** What the guard decides: "allow", or the address it sends to. */
  async function decide(guard: CanActivateFn, me?: Me | null): Promise<string> {
    const result = TestBed.runInInjectionContext(() =>
      guard({} as ActivatedRouteSnapshot, {} as RouterStateSnapshot),
    );
    const pending = isObservable(result) ? firstValueFrom(result as Observable<unknown>) : result;
    if (me !== undefined) {
      const request = harness.server.expectOne('/api/auth/me');
      if (me) {
        request.flush(me);
      } else {
        request.flush({ detail: 'Sign in required.' }, UNAUTHORIZED);
      }
    }
    const value = await pending;
    return value === true ? 'allow' : String(value);
  }

  const temporary = { ...ME, must_change_password: true };

  it('lets only signed-in people into the app', async () => {
    expect(await decide(signedInGuard, null)).toBe('/admin/login');
    expect(await decide(signedInGuard, ME)).toBe('allow');
  });

  it('holds a temporary password at the change screen', async () => {
    expect(await decide(signedInGuard, temporary)).toBe('/admin/change-password');
    expect(await decide(temporaryPasswordGuard)).toBe('allow');
  });

  it('keeps the change screen away from everyone else', async () => {
    expect(await decide(temporaryPasswordGuard, ME)).toBe('/admin');
  });

  it('sends signed-in people past the sign-in page', async () => {
    expect(await decide(signedOutGuard, null)).toBe('allow');
    expect(await decide(signedOutGuard, ME)).toBe('/admin');
  });

  it('allows a second step only right after the password', async () => {
    expect(await decide(pendingGuard('code'))).toBe('/admin/login');
    TestBed.inject(AuthStore).pending.set('code');
    expect(await decide(pendingGuard('code'))).toBe('allow');
    expect(await decide(pendingGuard('setup'))).toBe('/admin/login');
  });

  it('keeps admin screens for the admin', async () => {
    expect(await decide(adminGuard, ME)).toBe('/admin');
    TestBed.inject(AuthStore).me.set({ ...ME, role: 'admin' });
    expect(await decide(adminGuard)).toBe('allow');
  });
});
