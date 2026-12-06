import { ComponentFixture, TestBed } from '@angular/core/testing';
import { Account, AuditEntry } from '../core/models';
import { Harness, ME, setUp, submit, type } from '../testing';
import { AuthStore } from '../core/auth.store';
import { AccessLogPageComponent } from './access-log-page.component';
import { AccountsPageComponent } from './accounts-page.component';
import { describeDetail } from './audit-labels';

const ADMIN = { ...ME, role: 'admin' as const };

const OTHER: Account = {
  id: '2',
  email: 'other@example.test',
  full_name: 'Other Person',
  role: 'counsellor',
  is_active: true,
  mfa_enabled: true,
  must_change_password: false,
  last_login_at: null,
  created_at: '2026-12-01T00:00:00Z',
};

const SELF: Account = { ...OTHER, id: ME.id, full_name: ME.full_name, role: 'admin' };

function press(fixture: ComponentFixture<unknown>, label: string, within = ''): void {
  const page = fixture.nativeElement as HTMLElement;
  Array.from(page.querySelectorAll<HTMLButtonElement>(`${within} button`))
    .find((button) => button.textContent?.trim() === label)!
    .click();
  fixture.detectChanges();
}

describe('accounts screen', () => {
  let harness: Harness;
  beforeEach(() => {
    harness = setUp();
    TestBed.inject(AuthStore).me.set(ADMIN);
  });
  afterEach(() => harness.server.verify());

  function list(): void {
    harness.server
      .expectOne((r) => r.method === 'GET' && r.url === '/api/admin/users')
      .flush({ items: [SELF, OTHER], total: 2 });
  }

  function open(): [ComponentFixture<AccountsPageComponent>, HTMLElement] {
    const fixture = TestBed.createComponent(AccountsPageComponent);
    fixture.detectChanges();
    list();
    fixture.detectChanges();
    return [fixture, fixture.nativeElement as HTMLElement];
  }

  it('offers no changes to your own account', () => {
    const [, page] = open();
    const [mine, theirs] = Array.from(page.querySelectorAll('.account'));
    expect(mine.querySelector('button')).toBeNull();
    expect(theirs.querySelectorAll('button').length).toBe(2);
  });

  it('disables only after a confirmation', () => {
    const [fixture] = open();
    press(fixture, 'Disable');
    harness.server.expectNone('/api/admin/users/2');
    press(fixture, 'Disable', '[role=dialog]');
    const change = harness.server.expectOne('/api/admin/users/2');
    expect(change.request.body).toEqual({ is_active: false });
    change.flush({ ...OTHER, is_active: false });
    list();
  });

  it('shows a temporary password once', () => {
    const [fixture, page] = open();
    press(fixture, 'New account');
    type(page, '[formcontrolname=full_name]', 'New Person');
    type(page, '[formcontrolname=email]', 'new@example.test');
    submit(page);
    const create = harness.server.expectOne((r) => r.method === 'POST');
    expect(create.request.body).toEqual({
      full_name: 'New Person',
      email: 'new@example.test',
      role: 'counsellor',
    });
    create.flush({
      user: { ...OTHER, full_name: 'New Person' },
      temporary_password: 'temp-pass-1',
    });
    list();
    fixture.detectChanges();
    expect(page.querySelector('.secret')?.textContent).toContain('temp-pass-1');
    press(fixture, 'I have passed it on');
    expect(page.textContent).not.toContain('temp-pass-1');
  });
});

describe('access log screen', () => {
  let harness: Harness;
  beforeEach(() => (harness = setUp()));
  afterEach(() => harness.server.verify());

  const entry: AuditEntry = {
    id: 'e1',
    at: '2026-12-06T05:00:00Z',
    action: 'client.updated',
    user_id: '2',
    user_name: 'Other Person',
    entity_type: 'client',
    entity_id: 'c1',
    client_id: 'c1',
    client_code: 'PC-0001',
    client_name: 'Test Client',
    ip: '127.0.0.1',
    user_agent: null,
    detail: { fields_1: 'phone,risk_flag' },
  };

  const log = () => harness.server.expectOne((r) => r.url === '/api/admin/audit');

  it('asks for one client when the address names one, and filters', () => {
    const fixture = TestBed.createComponent(AccessLogPageComponent);
    fixture.componentRef.setInput('client', 'c1');
    fixture.detectChanges();
    harness.server
      .expectOne((r) => r.url === '/api/admin/users')
      .flush({ items: [OTHER], total: 1 });
    const first = log();
    expect(first.request.params.toString()).toBe('client_id=c1&page=1');
    first.flush({ items: [entry], total: 2 });
    fixture.detectChanges();
    const page = fixture.nativeElement as HTMLElement;
    expect(page.querySelector('li')?.textContent).toContain('Changed a client file');
    expect(page.querySelector('li')?.textContent).toContain('fields: phone, risk flag');
    expect(page.querySelector('li .client-name')?.textContent).toBe('Test Client');
    press(fixture, 'Show more');
    const second = log();
    expect(second.request.params.get('page')).toBe('2');
    second.flush({ items: [{ ...entry, id: 'e2' }], total: 2 });
    const view = fixture.componentInstance;
    expect(view.who({ ...entry, user_name: null })).toBe('Not signed in');
    expect(view.who({ ...entry, user_name: null, user_agent: 'command line' })).toBe(
      'Command line',
    );
    fixture.componentInstance.filters.patchValue({ action: 'note.signed' });
    const filtered = log();
    expect(filtered.request.params.toString()).toBe('action=note.signed&client_id=c1&page=1');
    filtered.flush({ items: [], total: 0 });
  });

  it('puts the stored codes into words', () => {
    expect(describeDetail({ change: 'mfa_reset' })).toBe('change: mfa reset');
    expect(describeDetail({})).toBe('');
  });
});
