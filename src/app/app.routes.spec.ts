import { TestBed } from '@angular/core/testing';
import { provideRouter, withComponentInputBinding } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { routes } from './app.routes';
import { SERVICES } from './features/services/services.data';

describe('routes', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideRouter(routes, withComponentInputBinding())],
    });
  });

  const pages: [url: string, heading: string][] = [
    ['/', 'Top Therapists in Chennai'],
    ['/about', 'Best Therapist In Chennai'],
    ['/no-such-page', 'Page not found'],
    ...SERVICES.map((s): [string, string] => [`/services/${s.slug}`, s.title]),
  ];

  for (const [url, heading] of pages) {
    it(`renders ${url}`, async () => {
      const harness = await RouterTestingHarness.create(url);
      expect(harness.routeNativeElement?.querySelector('h1')?.textContent).toContain(heading);
    });
  }

  it('has a unique slug for every service', () => {
    expect(new Set(SERVICES.map((s) => s.slug)).size).toBe(SERVICES.length);
  });
});
