import { HttpErrorResponse } from '@angular/common/http';

/** The API's message for a missing or ended session. */
export const SIGN_IN_REQUIRED = 'Sign in required.';

/** A sentence that can be shown to the person using the app. */
export function errorMessage(error: unknown): string {
  if (error instanceof HttpErrorResponse) {
    const detail: unknown = error.error?.detail;
    if (typeof detail === 'string') {
      return detail;
    }
    if (error.status === 0 || error.status >= 500) {
      return 'Cannot reach the server. Check that it is running and try again.';
    }
  }
  return 'Something went wrong. Try again.';
}
