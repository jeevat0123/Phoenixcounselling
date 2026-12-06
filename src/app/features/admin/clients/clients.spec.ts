import { ComponentFixture, TestBed, fakeAsync, tick } from '@angular/core/testing';
import { ClientChanges } from '../core/clients.store';
import { Client, ClientRow } from '../core/models';
import { ToastService } from '../core/toast.service';
import { telLink, whatsappLink } from '../shared/labels';
import { Harness, setUp, submit, type } from '../testing';
import { ClientFormComponent } from './client-form.component';
import { ClientPageComponent } from './client-page.component';
import { ClientsPageComponent, SEARCH_DELAY_MS } from './clients-page.component';

const CLIENT: Client = {
  id: 'c1',
  code: 'PC-0001',
  full_name: 'Test Client',
  preferred_name: null,
  phone: '98400 11111',
  email: 'a@example.test',
  date_of_birth: null,
  gender: null,
  guardian_name: null,
  guardian_phone: null,
  emergency_name: null,
  emergency_phone: null,
  emergency_relation: null,
  referral_source: null,
  presenting_concerns: 'Sleep',
  status: 'paused',
  risk_flag: false,
  risk_details: null,
  tags: ['eap'],
  closed_at: null,
  closed_reason: null,
  ai_consent: false,
  ai_consent_at: null,
  ai_consent_scope: null,
};

const row = (id: string, name: string): ClientRow => ({
  ...CLIENT,
  id,
  full_name: name,
  status: 'active',
  last_session_at: null,
  next_session_at: null,
});

describe('client list', () => {
  let harness: Harness;
  beforeEach(() => (harness = setUp()));
  afterEach(() => harness.server.verify());

  function open(): [ComponentFixture<ClientsPageComponent>, HTMLElement] {
    const fixture = TestBed.createComponent(ClientsPageComponent);
    fixture.detectChanges();
    return [fixture, fixture.nativeElement as HTMLElement];
  }

  function answer(rows: ClientRow[], total = rows.length): string {
    const request = harness.server.expectOne((r) => r.url === '/api/clients');
    request.flush({ items: rows, total });
    return request.request.params.toString();
  }

  const chip = (page: HTMLElement, label: string) =>
    Array.from(page.querySelectorAll<HTMLButtonElement>('.chip')).find((button) =>
      button.textContent?.includes(label),
    )!;

  it('shows active clients first and filters with the chips', () => {
    const [fixture, page] = open();
    expect(answer([row('c1', 'Anitha Test')])).toBe('status=active&page=1');
    fixture.detectChanges();
    expect(page.querySelector('.client-name')?.textContent).toContain('Anitha Test');
    chip(page, 'Closed').click();
    expect(answer([])).toBe('status=closed&page=1');
    chip(page, 'Flagged').click();
    expect(answer([])).toBe('flagged=true&page=1');
    chip(page, 'All').click();
    expect(answer([])).toBe('page=1');
    fixture.detectChanges();
    expect(page.textContent).toContain('No clients here yet.');
  });

  it('searches every file once typing pauses', fakeAsync(() => {
    const [fixture, page] = open();
    answer([]);
    type(page, 'input', 'an');
    tick(SEARCH_DELAY_MS - 1);
    type(page, 'input', 'ani');
    tick(SEARCH_DELAY_MS);
    expect(answer([])).toBe('q=ani&page=1');
    fixture.detectChanges();
    expect(page.querySelector('.chips')).toBeNull();
    expect(page.textContent).toContain('No client matches that.');
  }));

  it('adds further pages and reloads when a file changes', () => {
    const [fixture, page] = open();
    answer([row('c1', 'A')], 2);
    fixture.detectChanges();
    page.querySelector<HTMLButtonElement>('.list > button')!.click();
    expect(answer([row('c2', 'B')], 2)).toBe('status=active&page=2');
    fixture.detectChanges();
    expect(page.querySelectorAll('.rows li').length).toBe(2);
    TestBed.inject(ClientChanges).announce();
    expect(answer([row('c1', 'A')])).toBe('status=active&page=1');
    fixture.detectChanges();
    expect(page.querySelectorAll('.rows li').length).toBe(1);
  });
});

describe('client form', () => {
  beforeEach(() => setUp());

  function open(client: Client | null) {
    const fixture = TestBed.createComponent(ClientFormComponent);
    fixture.componentRef.setInput('client', client);
    fixture.detectChanges();
    const sent: unknown[] = [];
    fixture.componentInstance.save.subscribe((value) => sent.push(value));
    const page = fixture.nativeElement as HTMLElement;
    const send = () => {
      submit(page);
      fixture.detectChanges();
    };
    return { fixture, page, sent, send };
  }

  it('needs only a name and a phone number', () => {
    const { page, sent, send } = open(null);
    expect(page.querySelectorAll('input').length).toBe(2);
    send();
    expect(page.querySelector('[role=alert]')?.textContent).toContain('Enter the name.');
    type(page, '[formcontrolname=full_name]', 'New Person');
    type(page, '[formcontrolname=phone]', 'call me');
    send();
    expect(sent).toEqual([]);
    type(page, '[formcontrolname=phone]', '+91 98400 22222');
    send();
    expect(sent).toEqual([{ full_name: 'New Person', phone: '+91 98400 22222' }]);
  });

  it('shows the other fields on request', () => {
    const { fixture, page } = open(null);
    page.querySelector<HTMLButtonElement>('button[type=button]')!.click();
    fixture.detectChanges();
    expect(page.querySelector('[formcontrolname=presenting_concerns]')).not.toBeNull();
  });

  it('sends only what changed when editing', () => {
    const { page, sent, send } = open(CLIENT);
    send();
    type(page, '[formcontrolname=email]', '');
    type(page, '[formcontrolname=tags]', 'eap, weekly, ');
    page.querySelector<HTMLInputElement>('[formcontrolname=risk_flag]')!.click();
    send();
    expect(sent).toEqual([{}, { email: null, tags: ['eap', 'weekly'], risk_flag: true }]);
  });
});

describe('client file', () => {
  let harness: Harness;
  beforeEach(() => (harness = setUp()));
  afterEach(() => harness.server.verify());

  function open() {
    const fixture = TestBed.createComponent(ClientPageComponent);
    fixture.componentRef.setInput('id', 'c1');
    fixture.detectChanges();
    harness.server.expectOne('/api/clients/c1').flush(CLIENT);
    harness.server
      .expectOne((r) => r.url === '/api/clients/c1/sessions')
      .flush({ items: [], total: 0 });
    fixture.detectChanges();
    const page = fixture.nativeElement as HTMLElement;
    const press = (label: string) => {
      Array.from(page.querySelectorAll('button'))
        .find((button) => button.textContent?.trim() === label)!
        .click();
      fixture.detectChanges();
    };
    return { fixture, page, press };
  }

  it('offers a call and WhatsApp', () => {
    const { page } = open();
    const links = Array.from(page.querySelectorAll<HTMLAnchorElement>('.actions a'));
    expect(links.map((link) => link.getAttribute('href'))).toEqual([
      'tel:9840011111',
      'https://wa.me/919840011111',
      '/admin/add/note?client=c1',
    ]);
    expect(page.querySelector('h1 .client-name')?.textContent).toBe('Test Client');
  });

  it('closes a file with a reason and can undo it', () => {
    const { fixture, page, press } = open();
    press('Details');
    press('Close file');
    press('Close file');
    harness.server.expectNone('/api/clients/c1/close');
    expect(page.querySelector('[role=alert]')?.textContent).toContain('Say why');
    fixture.componentInstance.reason.setValue('Finished');
    press('Close file');
    const close = harness.server.expectOne('/api/clients/c1/close');
    expect(close.request.body).toEqual({ reason: 'Finished' });
    close.flush({ ...CLIENT, status: 'closed' });
    fixture.detectChanges();
    expect(page.textContent).toContain('Reopen');

    const toasts = TestBed.inject(ToastService);
    toasts.undo(toasts.toasts()[0]);
    harness.server.expectOne('/api/clients/c1/reopen').flush({ ...CLIENT, status: 'active' });
    // It was paused before, so it goes back to paused.
    const restore = harness.server.expectOne('/api/clients/c1');
    expect(restore.request.body).toEqual({ status: 'paused' });
    restore.flush(CLIENT);
    fixture.detectChanges();
    expect(page.textContent).toContain('Paused');
  });

  it('saves edits and shows the reason when that fails', () => {
    const { fixture, page, press } = open();
    press('Details');
    press('Edit details');
    type(page, '[formcontrolname=gender]', 'woman');
    submit(page);
    harness.server
      .expectOne('/api/clients/c1')
      .flush({ detail: 'Not found.' }, { status: 404, statusText: 'Not Found' });
    fixture.detectChanges();
    expect(page.querySelector('[role=alert]')?.textContent).toContain('Not found.');
    submit(page);
    harness.server.expectOne('/api/clients/c1').flush({ ...CLIENT, gender: 'woman' });
    fixture.detectChanges();
    expect(page.querySelector('app-client-form')).toBeNull();
  });
});

describe('phone links', () => {
  it('adds the Indian country code only when none is given', () => {
    expect(whatsappLink('098400 11111')).toBe('https://wa.me/919840011111');
    expect(whatsappLink('+44 20 7946 0000')).toBe('https://wa.me/442079460000');
    expect(telLink('+91 98400 11111')).toBe('tel:+919840011111');
  });
});
