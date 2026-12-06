import { TextFieldModule } from '@angular/cdk/text-field';
import { DOCUMENT, DatePipe } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  inject,
  input,
  signal,
} from '@angular/core';
import { takeUntilDestroyed, toObservable } from '@angular/core/rxjs-interop';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';
import { CanDeactivateFn, RouterLink } from '@angular/router';
import {
  EMPTY,
  Observable,
  Subject,
  catchError,
  forkJoin,
  map,
  of,
  startWith,
  switchMap,
  tap,
} from 'rxjs';
import { errorMessage } from '../core/api-error';
import { ApiService } from '../core/api.service';
import { AuthStore } from '../core/auth.store';
import { ClientChanges } from '../core/clients.store';
import { Client, SessionInput, SessionNote, TherapySession } from '../core/models';
import { ToastService } from '../core/toast.service';
import { DialogComponent } from '../shared/dialog.component';
import { ATTENDANCE_LABELS, MODE_LABELS, PRACTICE_ZONE } from '../shared/labels';
import { NoteDraft } from './note-draft';
import { SessionFormComponent } from './session-form.component';

export const NOTE_BOXES = [
  { name: 'client_shared', label: 'What the client shared' },
  { name: 'observations', label: 'What I observed' },
  { name: 'interventions', label: 'What we did' },
  { name: 'plan_homework', label: 'Plan & homework' },
] as const;

/** One session and its note: a draft that saves itself, or a signed note that never changes. */
@Component({
  selector: 'app-note-page',
  imports: [
    DatePipe,
    DialogComponent,
    ReactiveFormsModule,
    RouterLink,
    SessionFormComponent,
    TextFieldModule,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './note-page.component.html',
  styleUrl: './note-page.component.css',
  host: { '(window:beforeunload)': 'warnBeforeClosing($event)' },
})
export class NotePageComponent {
  readonly id = input.required<string>();

  private readonly api = inject(ApiService);
  private readonly changes = inject(ClientChanges);
  private readonly toasts = inject(ToastService);

  protected readonly boxes = NOTE_BOXES;
  protected readonly modes = MODE_LABELS;
  protected readonly attendance = ATTENDANCE_LABELS;
  protected readonly zone = PRACTICE_ZONE;

  protected readonly session = signal<TherapySession | null>(null);
  protected readonly client = signal<Client | null>(null);
  protected readonly note = signal<SessionNote | null>(null);
  readonly draft = signal<NoteDraft | null>(null);
  protected readonly error = signal('');
  protected readonly busy = signal(false);
  protected readonly editing = signal(false);
  protected readonly confirming = signal(false);
  protected readonly adding = signal(false);

  private readonly builder = inject(FormBuilder).nonNullable;
  readonly markAttended = this.builder.control(true);
  readonly addendum = this.builder.control('');
  private readonly reloads = new Subject<void>();

  constructor() {
    const document = inject(DOCUMENT);
    // A phone may close an app that is out of sight, so save as soon as it goes.
    const hidden = () => {
      if (document.visibilityState === 'hidden') {
        this.draft()?.save();
      }
    };
    document.addEventListener('visibilitychange', hidden);
    inject(DestroyRef).onDestroy(() => {
      document.removeEventListener('visibilitychange', hidden);
      this.draft()?.close();
    });
    // The same screen stays when another note is opened over it, so start again for each one.
    toObservable(this.id)
      .pipe(
        switchMap((id) =>
          this.reloads.pipe(
            startWith(undefined),
            tap(() => this.reset()),
            switchMap(() => this.load(id)),
          ),
        ),
        takeUntilDestroyed(),
      )
      .subscribe();
  }

  reload(): void {
    this.reloads.next();
  }

  save(): void {
    this.draft()?.save();
  }

  askToSign(): void {
    this.markAttended.setValue(true);
    this.error.set('');
    this.confirming.set(true);
  }

  keepDraft(): void {
    this.confirming.set(false);
  }

  /** Whether signing should offer to mark the session as attended. */
  stillScheduled(): boolean {
    const session = this.session();
    return session?.attendance === 'scheduled' && new Date(session.starts_at) <= new Date();
  }

  sign(): void {
    const draft = this.draft()!;
    const id = this.id();
    const mark = this.stillScheduled() && this.markAttended.value;
    this.confirming.set(false);
    this.busy.set(true);
    this.error.set('');
    // Nothing may be typed between the last save and the signature.
    draft.form.disable({ emitEvent: false });
    const marked: Observable<TherapySession | null> = mark
      ? this.api.updateSession(id, { attendance: 'attended' })
      : of(null);
    draft
      .settle()
      .pipe(
        switchMap((version) =>
          marked.pipe(
            tap((session) => session && this.session.set(session)),
            switchMap(() => this.api.signNote(id, version)),
          ),
        ),
      )
      .subscribe({
        next: (note) => {
          this.changes.announce();
          this.toasts.show('Note signed.');
          if (id !== this.id()) {
            return;
          }
          this.busy.set(false);
          this.note.set(note);
          this.draft.set(null);
          if (note.risk_concern) {
            this.client.update((client) => client && { ...client, risk_flag: true });
          }
        },
        error: (failure: unknown) => {
          draft.form.enable({ emitEvent: false });
          if (id !== this.id()) {
            this.toasts.show('A note was not signed. Open it and try again.');
            return;
          }
          this.busy.set(false);
          this.error.set(`Not signed. ${errorMessage(failure)}`);
        },
      });
  }

  changeDetails(open: boolean): void {
    this.editing.set(open);
  }

  saveDetails(changes: SessionInput): void {
    if (!Object.keys(changes).length) {
      this.editing.set(false);
      return;
    }
    this.busy.set(true);
    this.error.set('');
    const id = this.id();
    this.api.updateSession(id, changes).subscribe({
      next: (session) => {
        this.changes.announce();
        if (id !== this.id()) {
          return;
        }
        this.busy.set(false);
        this.editing.set(false);
        this.session.set(session);
      },
      error: (failure: unknown) => {
        this.busy.set(false);
        this.error.set(errorMessage(failure));
      },
    });
  }

  addAddendum(): void {
    const body = this.addendum.value.trim();
    if (!body) {
      this.error.set('Write the addendum first.');
      return;
    }
    if (this.busy()) {
      return;
    }
    this.busy.set(true);
    this.error.set('');
    const id = this.id();
    this.api.addAddendum(id, body).subscribe({
      next: (added) => {
        if (id !== this.id()) {
          return;
        }
        this.busy.set(false);
        this.adding.set(false);
        this.addendum.reset();
        this.note.update((note) => note && { ...note, addenda: [...note.addenda, added] });
      },
      error: (failure: unknown) => {
        this.busy.set(false);
        this.error.set(errorMessage(failure));
      },
    });
  }

  startAddendum(open: boolean): void {
    this.adding.set(open);
    this.error.set('');
  }

  /** Text that leaving would lose, because saving it has failed. */
  stuck(): boolean {
    const draft = this.draft();
    const state = draft?.state();
    return !!draft?.pending() && (state === 'failed' || state === 'conflict');
  }

  warnBeforeClosing(event: Event): void {
    if (this.draft()?.pending() || this.addendum.value.trim()) {
      event.preventDefault();
    }
  }

  private load(id: string) {
    return forkJoin([this.api.session(id), this.api.note(id)]).pipe(
      switchMap(([session, note]) =>
        this.api.client(session.client_id).pipe(map((client) => ({ session, note, client }))),
      ),
      tap(({ session, note, client }) => {
        this.session.set(session);
        this.client.set(client);
        this.note.set(note);
        if (note.status === 'draft') {
          this.draft.set(
            new NoteDraft(
              note,
              (text) => this.api.saveNote(id, text),
              (message) => this.toasts.show(message),
            ),
          );
        }
      }),
      catchError((failure: unknown) => {
        this.error.set(errorMessage(failure));
        return EMPTY;
      }),
    );
  }

  private reset(): void {
    this.draft()?.close();
    this.draft.set(null);
    this.session.set(null);
    this.client.set(null);
    this.note.set(null);
    this.error.set('');
    this.busy.set(false);
    this.editing.set(false);
    this.confirming.set(false);
    this.adding.set(false);
    this.addendum.reset();
  }
}

/** Asks before leaving text that could not be saved. Never stands in the way of signing out. */
export const unsavedNoteGuard: CanDeactivateFn<NotePageComponent> = (page) =>
  !inject(AuthStore).me() ||
  !page.stuck() ||
  confirm('This note has changes that are not saved. Leave and lose them?');
