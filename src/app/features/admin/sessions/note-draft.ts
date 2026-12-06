import { HttpErrorResponse } from '@angular/common/http';
import { signal } from '@angular/core';
import { FormControl, FormGroup } from '@angular/forms';
import { AsyncSubject, Observable, of, throwError } from 'rxjs';
import { errorMessage } from '../core/api-error';
import { NoteText, SessionNote } from '../core/models';

export const AUTOSAVE_DELAY_MS = 2000;
export const RETRY_DELAY_MS = 10_000;

export type SaveState = 'untouched' | 'unsaved' | 'saving' | 'saved' | 'failed' | 'conflict';

type Send = (text: NoteText & { version: number }) => Observable<SessionNote>;

/**
 * One note being written, saved by itself. It outlives its screen: whatever is still unsaved when
 * the screen is left is sent all the same.
 */
export class NoteDraft {
  readonly state = signal<SaveState>('untouched');
  readonly savedAt = signal<Date | null>(null);
  readonly problem = signal('');
  readonly form: FormGroup<{
    client_shared: FormControl<string>;
    observations: FormControl<string>;
    interventions: FormControl<string>;
    plan_homework: FormControl<string>;
    risk_concern: FormControl<boolean>;
  }>;

  private version: number;
  private edits = 0;
  private savedEdits = 0;
  private sending = false;
  private closed = false;
  private timer: ReturnType<typeof setTimeout> | undefined;
  private waiting: AsyncSubject<number>[] = [];

  constructor(
    note: SessionNote,
    private readonly send: Send,
    /** Told when text could not be saved after the screen was left. */
    private readonly lost: (message: string) => void,
  ) {
    const text = (value: string | null) => new FormControl(value ?? '', { nonNullable: true });
    this.form = new FormGroup({
      client_shared: text(note.client_shared),
      observations: text(note.observations),
      interventions: text(note.interventions),
      plan_homework: text(note.plan_homework),
      risk_concern: new FormControl(note.risk_concern, { nonNullable: true }),
    });
    this.version = note.version;
    this.form.valueChanges.subscribe(() => this.changed());
  }

  /** Whether the server does not yet have everything typed. */
  pending(): boolean {
    return this.sending || this.edits !== this.savedEdits;
  }

  save(): void {
    clearTimeout(this.timer);
    if (this.sending || this.edits === this.savedEdits || this.state() === 'conflict') {
      return;
    }
    const upTo = this.edits;
    this.sending = true;
    this.state.set('saving');
    this.send({ ...this.text(), version: this.version }).subscribe({
      next: (note) => {
        this.sending = false;
        this.version = note.version;
        this.savedEdits = upTo;
        this.savedAt.set(new Date());
        this.problem.set('');
        if (this.edits === upTo) {
          this.state.set('saved');
          this.settled((waiter) => {
            waiter.next(this.version);
            waiter.complete();
          });
        } else if (this.closed || this.waiting.length) {
          this.save();
        } else {
          this.state.set('unsaved');
          this.later(AUTOSAVE_DELAY_MS);
        }
      },
      error: (failure: unknown) => {
        this.sending = false;
        const conflict = failure instanceof HttpErrorResponse && failure.status === 409;
        this.state.set(conflict ? 'conflict' : 'failed');
        this.problem.set(errorMessage(failure));
        this.settled((waiter) => waiter.error(failure));
        if (this.closed) {
          this.lost('The last changes to a note could not be saved. Open it and check.');
        } else if (!conflict) {
          this.later(RETRY_DELAY_MS);
        }
      },
    });
  }

  /** Saves what is left and answers with the version the server then has. */
  settle(): Observable<number> {
    if (this.state() === 'conflict') {
      return throwError(() => new Error(this.problem()));
    }
    if (!this.pending()) {
      return of(this.version);
    }
    const waiter = new AsyncSubject<number>();
    this.waiting.push(waiter);
    this.save();
    return waiter;
  }

  /** The screen is being left. */
  close(): void {
    this.closed = true;
    this.save();
    clearTimeout(this.timer);
  }

  text(): NoteText {
    const value = this.form.getRawValue();
    return {
      client_shared: value.client_shared || null,
      observations: value.observations || null,
      interventions: value.interventions || null,
      plan_homework: value.plan_homework || null,
      risk_concern: value.risk_concern,
    };
  }

  private changed(): void {
    this.edits += 1;
    // After a conflict nothing more is sent: it would overwrite what was saved elsewhere.
    if (this.state() === 'conflict') {
      return;
    }
    this.state.set(this.sending ? 'saving' : 'unsaved');
    this.later(AUTOSAVE_DELAY_MS);
  }

  private later(delay: number): void {
    clearTimeout(this.timer);
    this.timer = setTimeout(() => this.save(), delay);
  }

  private settled(tell: (waiter: AsyncSubject<number>) => void): void {
    this.waiting.splice(0).forEach(tell);
  }
}
