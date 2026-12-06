import { DOCUMENT } from '@angular/common';
import { HttpErrorResponse, HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { catchError, tap, throwError } from 'rxjs';
import { ServerContact } from './activity';
import { SIGN_IN_REQUIRED } from './api-error';
import { SessionService } from './session.service';

const SAFE_METHODS = new Set(['GET', 'HEAD', 'OPTIONS']);

export function readCookie(cookies: string, name: string): string | null {
  const found = cookies.split('; ').find((part) => part.startsWith(`${name}=`));
  return found ? decodeURIComponent(found.slice(name.length + 1)) : null;
}

/** Sends cookies and the CSRF header, and returns to sign-in when the session has ended. */
export const apiInterceptor: HttpInterceptorFn = (request, next) => {
  if (!request.url.startsWith('/api/')) {
    return next(request);
  }
  const document = inject(DOCUMENT);
  const session = inject(SessionService);
  const contact = inject(ServerContact);
  // Read for every request: the token changes whenever the session does.
  const token = readCookie(document.cookie, 'phoenix_csrf');
  const headers: Record<string, string> =
    token && !SAFE_METHODS.has(request.method) ? { 'X-CSRF-Token': token } : {};

  return next(request.clone({ withCredentials: true, setHeaders: headers })).pipe(
    tap(() => contact.touch()),
    catchError((error: unknown) => {
      // A wrong password or code is also 401, so the message tells them apart. Asking who is
      // signed in is left to the route guards, and signing out already leads to sign-in.
      const ownBusiness = ['/api/auth/me', '/api/auth/logout'].includes(request.url);
      if (
        error instanceof HttpErrorResponse &&
        error.status === 401 &&
        error.error?.detail === SIGN_IN_REQUIRED &&
        !ownBusiness
      ) {
        session.ended();
      }
      return throwError(() => error);
    }),
  );
};
