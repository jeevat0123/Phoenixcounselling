import { TestBed } from '@angular/core/testing';
import { Harness, ME, setUp } from '../../testing';
import { MorePageComponent } from './more-page.component';

describe('MorePageComponent', () => {
  let harness: Harness;
  beforeEach(() => (harness = setUp()));

  it('lists trusted devices and removes one', () => {
    const fixture = TestBed.createComponent(MorePageComponent);
    fixture.detectChanges();
    harness.server.expectOne('/api/auth/me').flush(ME);
    const device = {
      id: 'd1',
      label: 'Mozilla/5.0 (iPhone) Safari/605',
      created_at: '2026-12-06T00:00:00Z',
      last_used_at: '2026-12-06T00:00:00Z',
      expires_at: '2027-01-05T00:00:00Z',
    };
    harness.server.expectOne('/api/auth/devices').flush({ items: [device], total: 1 });
    fixture.detectChanges();
    const page = fixture.nativeElement as HTMLElement;
    expect(page.textContent).toContain('Safari on iPhone');
    expect(page.textContent).toContain(ME.email);
    page.querySelector<HTMLButtonElement>('li button')!.click();
    harness.server
      .expectOne('/api/auth/devices/d1')
      .flush(null, { status: 204, statusText: 'No Content' });
    harness.server.expectOne('/api/auth/devices').flush({ items: [], total: 0 });
    fixture.detectChanges();
    expect(page.textContent).toContain('None.');
  });
});
