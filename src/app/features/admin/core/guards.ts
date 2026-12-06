import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';
import { map } from 'rxjs';
import { AuthStore, PendingStep } from './auth.store';

/** Signed in, with no temporary password still to be replaced. */
export const signedInGuard: CanActivateFn = () => {
  const router = inject(Router);
  return inject(AuthStore)
    .load()
    .pipe(
      map((me) => {
        if (!me) {
          return router.parseUrl('/admin/login');
        }
        return me.must_change_password ? router.parseUrl('/admin/change-password') : true;
      }),
    );
};

export const temporaryPasswordGuard: CanActivateFn = () => {
  const router = inject(Router);
  return inject(AuthStore)
    .load()
    .pipe(
      map((me) => {
        if (!me) {
          return router.parseUrl('/admin/login');
        }
        return me.must_change_password ? true : router.parseUrl('/admin');
      }),
    );
};

export const signedOutGuard: CanActivateFn = () => {
  const router = inject(Router);
  return inject(AuthStore)
    .load()
    .pipe(map((me) => (me ? router.parseUrl('/admin') : true)));
};

/** The second sign-in steps make sense only right after the password. */
export function pendingGuard(step: PendingStep): CanActivateFn {
  return () => inject(AuthStore).pending() === step || inject(Router).parseUrl('/admin/login');
}

/** For the admin screens. The API refuses others in any case. */
export const adminGuard: CanActivateFn = () => {
  const router = inject(Router);
  return inject(AuthStore)
    .load()
    .pipe(map((me) => me?.role === 'admin' || router.parseUrl('/admin')));
};
