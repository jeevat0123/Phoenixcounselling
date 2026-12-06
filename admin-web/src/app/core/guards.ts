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
          return router.parseUrl('/login');
        }
        return me.must_change_password ? router.parseUrl('/change-password') : true;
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
          return router.parseUrl('/login');
        }
        return me.must_change_password ? true : router.parseUrl('/');
      }),
    );
};

export const signedOutGuard: CanActivateFn = () => {
  const router = inject(Router);
  return inject(AuthStore)
    .load()
    .pipe(map((me) => (me ? router.parseUrl('/') : true)));
};

/** The second sign-in steps make sense only right after the password. */
export function pendingGuard(step: PendingStep): CanActivateFn {
  return () => inject(AuthStore).pending() === step || inject(Router).parseUrl('/login');
}

/** For the admin screens. The API refuses others in any case. */
export const adminGuard: CanActivateFn = () => {
  const router = inject(Router);
  return inject(AuthStore)
    .load()
    .pipe(map((me) => me?.role === 'admin' || router.parseUrl('/')));
};
