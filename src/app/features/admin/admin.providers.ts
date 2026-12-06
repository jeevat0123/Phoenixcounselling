import {
  provideHttpClient,
  withFetch,
  withInterceptors,
  withNoXsrfProtection,
} from '@angular/common/http';
import { ServerContact } from './core/activity';
import { apiInterceptor } from './core/api.interceptor';
import { ApiService } from './core/api.service';
import { AuthStore } from './core/auth.store';
import { ClientChanges } from './core/clients.store';
import { IdleService } from './core/idle.service';
import { PrivacyService } from './core/privacy.service';
import { SessionService } from './core/session.service';
import { ToastService } from './core/toast.service';

export const ADMIN_SERVICES = [
  ApiService,
  AuthStore,
  ClientChanges,
  IdleService,
  PrivacyService,
  ServerContact,
  SessionService,
  ToastService,
];

/** Provided on the /admin route, so that the public pages never create any of it. */
export const ADMIN_PROVIDERS = [
  // The CSRF header uses our own cookie name, set by apiInterceptor.
  provideHttpClient(withFetch(), withInterceptors([apiInterceptor]), withNoXsrfProtection()),
  ...ADMIN_SERVICES,
];
