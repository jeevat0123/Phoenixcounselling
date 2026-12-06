import { TestBed } from '@angular/core/testing';
import { Today } from '../../core/models';
import { Harness, setUp } from '../../testing';
import { TodayPageComponent, greeting } from './today-page.component';

const EMPTY_GROUP = { items: [], total: 0 };

const DAY: Today = {
  date: '2026-12-06',
  next: {
    session_id: 's1',
    client_id: 'c1',
    client_code: 'PC-0001',
    client_name: 'Test Client',
    risk_flag: true,
    session_number: 3,
    starts_at: '2026-12-06T05:00:00Z',
    duration_minutes: 50,
    mode: 'online',
    attendance: 'scheduled',
    note_status: 'draft',
  },
  today: [],
  drafts: EMPTY_GROUP,
  flagged: EMPTY_GROUP,
  follow_ups: EMPTY_GROUP,
};

describe('TodayPageComponent', () => {
  let harness: Harness;
  beforeEach(() => (harness = setUp()));

  function open(answer: Today): HTMLElement {
    const fixture = TestBed.createComponent(TodayPageComponent);
    fixture.detectChanges();
    harness.server.expectOne('/api/dashboard/today').flush(answer);
    fixture.detectChanges();
    return fixture.nativeElement as HTMLElement;
  }

  it('shows the next session in Indian time', () => {
    const page = open(DAY);
    expect(page.querySelector('.when')?.textContent).toContain('10:30 AM');
    expect(page.querySelector('.next .client-name')?.textContent).toBe('Test Client');
    expect(page.textContent).toContain('Session 3 · Online');
    expect(page.textContent).toContain('All caught up.');
  });

  it('lists what needs attention, with names that privacy mode can blur', () => {
    const page = open({
      ...DAY,
      next: null,
      drafts: { items: [DAY.next!], total: 1 },
      follow_ups: {
        items: [
          {
            client: {
              id: 'c2',
              code: 'PC-0002',
              full_name: 'Another Client',
              preferred_name: null,
              phone: '9000000000',
              status: 'active',
              risk_flag: false,
              tags: [],
            },
            last_session_at: null,
          },
        ],
        total: 1,
      },
    });
    expect(page.textContent).toContain('Nothing scheduled.');
    expect(page.textContent).toContain('Notes to finish (1)');
    expect(page.textContent).toContain('Not seen yet');
    const names = Array.from(page.querySelectorAll('.client-name')).map((e) => e.textContent);
    expect(names).toEqual(['Test Client', 'Another Client']);
  });

  it('greets by the time in India', () => {
    expect(greeting(new Date('2026-12-06T05:00:00Z'))).toBe('Good morning');
    expect(greeting(new Date('2026-12-06T08:00:00Z'))).toBe('Good afternoon');
    expect(greeting(new Date('2026-12-06T13:00:00Z'))).toBe('Good evening');
  });
});
