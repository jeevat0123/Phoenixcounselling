import { HttpClient } from '@angular/common/http';
import { EnvironmentInjector, createEnvironmentInjector } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { routes } from '../../app.routes';
import { ADMIN_PROVIDERS, ADMIN_SERVICES } from './admin.providers';

describe('admin route', () => {
  beforeEach(() => TestBed.configureTestingModule({ providers: [provideRouter([])] }));

  it('is mounted at /admin, outside the public layout', () => {
    expect(routes[0].path).toBe('admin');
    expect(routes[0].component).toBeUndefined();
  });

  it('provides everything its screens need, which public pages do not get', () => {
    expect(TestBed.inject(HttpClient, null, { optional: true })).toBeNull();
    const admin = createEnvironmentInjector(ADMIN_PROVIDERS, TestBed.inject(EnvironmentInjector));
    for (const service of ADMIN_SERVICES) {
      expect(admin.get<unknown>(service)).toBeInstanceOf(service);
    }
    admin.destroy();
  });
});
