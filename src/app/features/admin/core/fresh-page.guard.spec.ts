import { DOCUMENT } from '@angular/common';
import { Injector, runInInjectionContext } from '@angular/core';
import { ActivatedRouteSnapshot, RouterStateSnapshot } from '@angular/router';
import { freshPageGuard } from './fresh-page.guard';

describe('freshPageGuard', () => {
  function decide(tracker: object | null) {
    const assign = jasmine.createSpy('assign');
    const page = { querySelector: () => tracker, defaultView: { location: { assign } } };
    const injector = Injector.create({ providers: [{ provide: DOCUMENT, useValue: page }] });
    const allowed = runInInjectionContext(injector, () =>
      freshPageGuard({} as ActivatedRouteSnapshot, { url: '/admin' } as RouterStateSnapshot),
    );
    return { allowed, assign };
  }

  it('allows a page without analytics', () => {
    const { allowed, assign } = decide(null);
    expect(allowed).toBeTrue();
    expect(assign).not.toHaveBeenCalled();
  });

  it('reloads a page that has analytics on it', () => {
    const { allowed, assign } = decide({});
    expect(allowed).toBeFalse();
    expect(assign).toHaveBeenCalledOnceWith('/admin');
  });
});
