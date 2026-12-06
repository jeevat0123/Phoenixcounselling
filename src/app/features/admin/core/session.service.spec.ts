import { TestBed } from '@angular/core/testing';
import { Harness, ME, UNAUTHORIZED, setUp } from '../testing';
import { AuthStore } from './auth.store';
import { deviceName } from './device-name';
import { PRIVACY_KEY, PrivacyService } from './privacy.service';
import { SessionService } from './session.service';
import { ToastService } from './toast.service';

describe('SessionService', () => {
  let harness: Harness;
  beforeEach(() => (harness = setUp()));

  for (const status of [204, 401]) {
    it(`clears the account and shows sign-in when logout answers ${status}`, () => {
      const auth = TestBed.inject(AuthStore);
      auth.me.set(ME);
      TestBed.inject(SessionService).signOut();
      const request = harness.server.expectOne('/api/auth/logout');
      if (status === 204) {
        request.flush(null, { status, statusText: 'No Content' });
      } else {
        request.flush({ detail: 'Sign in required.' }, UNAUTHORIZED);
      }
      expect(auth.me()).toBeNull();
      expect(harness.navigations).toEqual(['/admin/login']);
    });
  }
});

describe('PrivacyService', () => {
  beforeEach(() => setUp());

  const root = document.documentElement;
  afterEach(() => {
    localStorage.removeItem(PRIVACY_KEY);
    root.classList.remove('privacy-mode', 'page-hidden');
  });

  it('remembers the choice and marks the page', () => {
    TestBed.inject(PrivacyService).set(true);
    expect(root.classList).toContain('privacy-mode');
    expect(localStorage.getItem(PRIVACY_KEY)).toBe('on');
  });

  it('blurs the page while the tab is hidden', () => {
    const state = spyOnProperty(document, 'visibilityState');
    const privacy = TestBed.inject(PrivacyService);
    state.and.returnValue('hidden');
    privacy.hideWhenAway();
    expect(root.classList).toContain('page-hidden');
    state.and.returnValue('visible');
    privacy.hideWhenAway();
    expect(root.classList).not.toContain('page-hidden');
  });
});

describe('ToastService', () => {
  beforeEach(() => setUp());

  it('offers undo once and then removes the message', () => {
    const toasts = TestBed.inject(ToastService);
    const undo = jasmine.createSpy('undo');
    toasts.show('Closed', undo);
    toasts.undo(toasts.toasts()[0]);
    expect(undo).toHaveBeenCalledTimes(1);
    expect(toasts.toasts()).toEqual([]);
  });
});

describe('deviceName', () => {
  it('shortens what the browser says about itself', () => {
    const android = 'Mozilla/5.0 (Linux; Android 15) Chrome/140.0 Mobile Safari/537.36';
    expect(deviceName(android)).toBe('Chrome on Android');
    expect(deviceName('Unknown device')).toBe('Unknown device');
  });
});
