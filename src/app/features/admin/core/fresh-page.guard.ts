import { DOCUMENT } from '@angular/common';
import { inject } from '@angular/core';
import { CanActivateFn } from '@angular/router';

/**
 * Analytics scripts must never share a page with client records. index.html does not load them
 * under /admin; if this page already has them, from a public address, it is loaded afresh.
 */
export const freshPageGuard: CanActivateFn = (_route, state) => {
  const document = inject(DOCUMENT);
  if (!document.querySelector('script[src*="googletagmanager.com"]')) {
    return true;
  }
  document.defaultView?.location.assign(state.url);
  return false;
};
