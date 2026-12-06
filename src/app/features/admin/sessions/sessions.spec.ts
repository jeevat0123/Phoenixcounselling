import {
  ComponentFixture,
  TestBed,
  discardPeriodicTasks,
  fakeAsync,
  tick,
} from '@angular/core/testing';
import { Client, SessionNote, TherapySession } from '../core/models';
import { ApiService } from '../core/api.service';
import { practiceMoment, practiceParts } from '../shared/labels';
import { Harness, setUp, type } from '../testing';
import { AUTOSAVE_DELAY_MS, RETRY_DELAY_MS } from './note-draft';
import { NotePageComponent } from './note-page.component';
import { SessionFormComponent } from './session-form.component';
import { todaysSession } from './todays-note';

const SESSION: TherapySession = {
  id: 's1',
  client_id: 'c1',
  session_number: 2,
  starts_at: '2026-12-01T05:00:00Z',
  duration_minutes: 50,
  mode: 'online',
  attendance: 'attended',
  note_status: 'draft',
};

const NOTE: SessionNote = {
  id: 'n1',
  therapy_session_id: 's1',
  client_shared: null,
  observations: null,
  interventions: null,
  plan_homework: null,
  risk_concern: false,
  status: 'draft',
  version: 1,
  signed_at: null,
  updated_at: '2026-12-01T05:00:00Z',
  addenda: [],
};

const CLIENT = { id: 'c1', full_name: 'Test Client', risk_flag: false } as Client;

const SHARED = 'textarea[name=client_shared]';
const CONFLICT = { status: 409, statusText: 'Conflict' };

describe('note screen', () => {
  let harness: Harness;
  let fixture: ComponentFixture<NotePageComponent>;
  let page: HTMLElement;

  beforeEach(() => (harness = setUp()));

  /** Inside fakeAsync, so that the autosave timer is a pretend one. */
  function open(session = SESSION, note = NOTE): void {
    fixture = TestBed.createComponent(NotePageComponent);
    fixture.componentRef.setInput('id', 's1');
    fixture.detectChanges();
    tick();
    harness.server.expectOne('/api/sessions/s1').flush(session);
    harness.server.expectOne('/api/sessions/s1/note').flush(note);
    harness.server.expectOne('/api/clients/c1').flush(CLIENT);
    page = fixture.nativeElement as HTMLElement;
    refresh();
  }

  function refresh(): void {
    fixture.detectChanges();
    tick(0);
    fixture.detectChanges();
  }

  function write(text: string): void {
    type(page, SHARED, text);
    refresh();
  }

  function press(label: string): void {
    Array.from(page.querySelectorAll('button'))
      .find((button) => button.textContent?.trim() === label)!
      .click();
    refresh();
  }

  const saveRequest = () =>
    harness.server.expectOne((r) => r.method === 'PUT' && r.url === '/api/sessions/s1/note');

  const nothingSent = () => harness.server.expectNone((r) => r.method !== 'GET');

  function finish(): void {
    fixture.destroy();
    harness.server.verify();
    discardPeriodicTasks();
    tick(60_000);
  }

  it('saves two seconds after typing stops, with the version it started from', fakeAsync(() => {
    open();
    write('Sl');
    tick(AUTOSAVE_DELAY_MS - 1);
    write('Slept badly');
    tick(AUTOSAVE_DELAY_MS - 1);
    nothingSent();
    tick(1);
    const first = saveRequest();
    expect(first.request.body).toEqual({
      client_shared: 'Slept badly',
      observations: null,
      interventions: null,
      plan_homework: null,
      risk_concern: false,
      version: 1,
    });
    first.flush({ ...NOTE, version: 2 });
    refresh();
    expect(page.querySelector('.status')?.textContent).toContain('Saved ·');
    write('Slept badly again');
    tick(AUTOSAVE_DELAY_MS);
    const second = saveRequest();
    expect(second.request.body.version).toBe(2);
    second.flush({ ...NOTE, version: 3 });
    finish();
  }));

  it('saves on leaving a box, and again for what was typed meanwhile', fakeAsync(() => {
    open();
    write('One');
    page.querySelector(SHARED)!.dispatchEvent(new Event('focusout', { bubbles: true }));
    const first = saveRequest();
    write('One two');
    tick(AUTOSAVE_DELAY_MS);
    nothingSent();
    first.flush({ ...NOTE, version: 2 });
    tick(AUTOSAVE_DELAY_MS);
    const second = saveRequest();
    expect(second.request.body.client_shared).toBe('One two');
    second.flush({ ...NOTE, version: 3 });
    finish();
  }));

  it('sends what is unsaved when the screen is left', fakeAsync(() => {
    open();
    write('Last words');
    fixture.destroy();
    saveRequest().flush({ ...NOTE, version: 2 });
    harness.server.verify();
    discardPeriodicTasks();
  }));

  it('tries again after a failure', fakeAsync(() => {
    open();
    write('Text');
    tick(AUTOSAVE_DELAY_MS);
    saveRequest().error(new ProgressEvent('error'));
    refresh();
    expect(page.querySelector('.status')?.textContent).toContain('Not saved.');
    tick(RETRY_DELAY_MS);
    saveRequest().flush({ ...NOTE, version: 2 });
    finish();
  }));

  it('stops saving after a conflict and keeps the text until reload', fakeAsync(() => {
    open();
    write('Mine');
    tick(AUTOSAVE_DELAY_MS);
    saveRequest().flush({ detail: 'This note changed elsewhere.' }, CONFLICT);
    refresh();
    expect(page.querySelector('[role=alert]')?.textContent).toContain('changed elsewhere');
    expect(page.querySelector<HTMLTextAreaElement>(SHARED)!.value).toBe('Mine');
    write('Mine still');
    tick(RETRY_DELAY_MS);
    nothingSent();
    press('Reload');
    harness.server.expectOne('/api/sessions/s1').flush(SESSION);
    harness.server.expectOne('/api/sessions/s1/note').flush({ ...NOTE, client_shared: 'Theirs' });
    harness.server.expectOne('/api/clients/c1').flush(CLIENT);
    refresh();
    expect(page.querySelector<HTMLTextAreaElement>(SHARED)!.value).toBe('Theirs');
    finish();
  }));

  it('asks before signing, saves first, then signs that version', fakeAsync(() => {
    open({ ...SESSION, attendance: 'scheduled' });
    write('Done');
    press('Sign note');
    expect(page.querySelector('[role=dialog]')?.textContent).toContain('cannot be changed');
    nothingSent();
    Array.from(page.querySelectorAll<HTMLButtonElement>('[role=dialog] button'))
      .find((button) => button.textContent?.trim() === 'Sign note')!
      .click();
    saveRequest().flush({ ...NOTE, version: 2 });
    const marked = harness.server.expectOne((r) => r.method === 'PATCH');
    expect(marked.request.body).toEqual({ attendance: 'attended' });
    marked.flush(SESSION);
    const sign = harness.server.expectOne('/api/sessions/s1/note/sign');
    expect(sign.request.body).toEqual({ version: 2 });
    sign.flush({ ...NOTE, status: 'signed', version: 3, signed_at: '2026-12-01T06:00:00Z' });
    refresh();
    expect(page.querySelector('textarea')).toBeNull();
    finish();
  }));

  it('does not sign when the save before it fails', fakeAsync(() => {
    open();
    write('Done');
    press('Sign note');
    fixture.componentInstance.sign();
    saveRequest().flush({ detail: 'This note changed elsewhere.' }, CONFLICT);
    refresh();
    harness.server.expectNone('/api/sessions/s1/note/sign');
    expect(page.textContent).toContain('Not signed.');
    finish();
  }));

  it('shows a signed note as text only, and takes addenda', fakeAsync(() => {
    open(SESSION, {
      ...NOTE,
      status: 'signed',
      signed_at: '2026-12-01T06:00:00Z',
      client_shared: 'Signed text',
    });
    expect(page.querySelector('textarea')).toBeNull();
    expect(page.textContent).toContain('Signed text');
    expect(page.textContent).not.toContain('Sign note');
    press('Add addendum');
    fixture.componentInstance.addendum.setValue('  A later thought ');
    press('Add to the note');
    const added = harness.server.expectOne('/api/sessions/s1/note/addenda');
    expect(added.request.body).toEqual({ body: 'A later thought' });
    added.flush({
      id: 'a1',
      body: 'A later thought',
      created_by_id: '1',
      created_at: NOTE.updated_at,
    });
    refresh();
    expect(page.querySelector('.addendum')?.textContent).toContain('A later thought');
    finish();
  }));
});

describe('session form', () => {
  beforeEach(() => setUp());

  function open(session: TherapySession | null) {
    const fixture = TestBed.createComponent(SessionFormComponent);
    fixture.componentRef.setInput('session', session);
    fixture.detectChanges();
    const sent: unknown[] = [];
    fixture.componentInstance.save.subscribe((value) => sent.push(value));
    return { form: fixture.componentInstance, sent };
  }

  it('books in Indian time', () => {
    const { form, sent } = open(null);
    expect(form.form.controls.time.value).toMatch(/^\d\d:00$/);
    form.form.patchValue({ date: '2026-12-07', time: '16:30' });
    form.submit();
    expect(sent).toEqual([
      {
        starts_at: '2026-12-07T16:30:00+05:30',
        duration_minutes: 50,
        mode: 'in_person',
        attendance: 'scheduled',
      },
    ]);
  });

  it('sends only what changed, and refuses nonsense', () => {
    const { form, sent } = open(SESSION);
    expect(form.form.controls.time.value).toBe('10:30');
    form.form.patchValue({ minutes: 0 });
    form.submit();
    expect(sent).toEqual([]);
    form.form.patchValue({ minutes: 50, attendance: 'no_show' });
    form.submit();
    expect(sent).toEqual([{ attendance: 'no_show' }]);
  });

  it('turns moments into the date in India and back', () => {
    expect(practiceParts('2026-12-06T20:00:00Z')).toEqual({ date: '2026-12-07', time: '01:30' });
    expect(practiceMoment('2026-12-07', '01:30')).toBe('2026-12-07T01:30:00+05:30');
  });
});

describe('quick note', () => {
  let harness: Harness;
  beforeEach(() => (harness = setUp()));
  afterEach(() => harness.server.verify());

  function ask(sessions: TherapySession[]): TherapySession[] {
    const answers: TherapySession[] = [];
    todaysSession(TestBed.inject(ApiService), 'c1').subscribe((found) => answers.push(found));
    harness.server
      .expectOne((r) => r.method === 'GET' && r.url === '/api/clients/c1/sessions')
      .flush({ items: sessions, total: sessions.length });
    return answers;
  }

  it("uses today's unfinished session", () => {
    const today = { ...SESSION, id: 's9', starts_at: new Date().toISOString() };
    expect(ask([today, SESSION])).toEqual([today]);
  });

  it('starts a new one when today has none to write in', () => {
    const now = new Date().toISOString();
    ask([
      SESSION,
      { ...SESSION, starts_at: now, note_status: 'signed' },
      { ...SESSION, starts_at: now, attendance: 'cancelled' },
    ]);
    const made = harness.server.expectOne((r) => r.method === 'POST');
    expect(made.request.body.attendance).toBe('attended');
    made.flush(SESSION);
  });
});
