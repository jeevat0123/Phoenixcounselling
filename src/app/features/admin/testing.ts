/** Shared setup for tests: the real interceptor and routes' neighbours, a fake server. */
import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { EnvironmentProviders, Provider } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { ADMIN_SERVICES } from './admin.providers';
import { apiInterceptor } from './core/api.interceptor';
import { Me } from './core/models';

export const ME: Me = {
  id: '1',
  email: 'someone@example.test',
  full_name: 'Test Person',
  role: 'counsellor',
  mfa_enabled: true,
  must_change_password: false,
  recovery_codes_left: 10,
  idle_seconds_left: 900,
};

export interface Harness {
  server: HttpTestingController;
  router: Router;
  navigations: string[];
}

export function setUp(...providers: (Provider | EnvironmentProviders)[]): Harness {
  TestBed.configureTestingModule({
    providers: [
      provideRouter([]),
      provideHttpClient(withInterceptors([apiInterceptor])),
      provideHttpClientTesting(),
      ...ADMIN_SERVICES,
      ...providers,
    ],
  });
  const router = TestBed.inject(Router);
  const navigations: string[] = [];
  spyOn(router, 'navigateByUrl').and.callFake((url) => {
    navigations.push(String(url));
    return Promise.resolve(true);
  });
  return { server: TestBed.inject(HttpTestingController), router, navigations };
}

export const UNAUTHORIZED = { status: 401, statusText: 'Unauthorized' };

export function type(element: HTMLElement, selector: string, value: string): void {
  const input = element.querySelector<HTMLInputElement>(selector)!;
  input.value = value;
  input.dispatchEvent(new Event('input'));
}

export function submit(element: HTMLElement): void {
  element.querySelector('form')!.dispatchEvent(new Event('submit'));
}
