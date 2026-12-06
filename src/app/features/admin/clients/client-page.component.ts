import { DatePipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, computed, inject, input, signal } from '@angular/core';
import { takeUntilDestroyed, toObservable } from '@angular/core/rxjs-interop';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { EMPTY, Observable, catchError, forkJoin, of, switchMap, tap } from 'rxjs';
import { errorMessage } from '../core/api-error';
import { ApiService } from '../core/api.service';
import { AuthStore } from '../core/auth.store';
import { ClientChanges } from '../core/clients.store';
import { Client, ClientInput, TherapySession } from '../core/models';
import { ToastService } from '../core/toast.service';
import {
  ATTENDANCE_LABELS,
  MODE_LABELS,
  PRACTICE_ZONE,
  STATUS_LABELS,
  telLink,
  whatsappLink,
} from '../shared/labels';
import { ClientFormComponent } from './client-form.component';

const TABS = ['Overview', 'Sessions', 'Notes', 'Details'] as const;
type Tab = (typeof TABS)[number];

/** One client's file. */
@Component({
  selector: 'app-client-page',
  imports: [ClientFormComponent, DatePipe, ReactiveFormsModule, RouterLink],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './client-page.component.html',
  styleUrl: './client-page.component.css',
})
export class ClientPageComponent {
  readonly id = input.required<string>();

  private readonly api = inject(ApiService);
  private readonly changes = inject(ClientChanges);
  private readonly toasts = inject(ToastService);
  protected readonly auth = inject(AuthStore);

  protected readonly tabs = TABS;
  protected readonly statuses = STATUS_LABELS;
  protected readonly modes = MODE_LABELS;
  protected readonly attendance = ATTENDANCE_LABELS;
  protected readonly zone = PRACTICE_ZONE;
  protected readonly tel = telLink;
  protected readonly whatsapp = whatsappLink;

  protected readonly client = signal<Client | null>(null);
  protected readonly sessions = signal<TherapySession[]>([]);
  protected readonly sessionCount = signal(0);
  /** Sessions with something to read or write: signed, or already begun and attended. */
  protected readonly noted = computed(() =>
    this.sessions().filter(
      (session) =>
        session.note_status === 'signed' ||
        (new Date(session.starts_at) <= new Date() &&
          session.attendance !== 'cancelled' &&
          session.attendance !== 'no_show'),
    ),
  );
  protected readonly tab = signal<Tab>('Overview');
  protected readonly editing = signal(false);
  protected readonly closing = signal(false);
  protected readonly busy = signal(false);
  protected readonly error = signal('');
  readonly reason = inject(FormBuilder).nonNullable.control('');
  private sessionPage = 1;

  constructor() {
    // The same component stays when another client is chosen from the list.
    toObservable(this.id)
      .pipe(
        tap(() => this.reset()),
        switchMap((id) =>
          forkJoin([this.api.client(id), this.api.sessions(id)]).pipe(
            catchError((failure: unknown) => {
              this.error.set(errorMessage(failure));
              return EMPTY;
            }),
          ),
        ),
        takeUntilDestroyed(),
      )
      .subscribe(([client, sessions]) => {
        this.client.set(client);
        this.sessions.set(sessions.items);
        this.sessionCount.set(sessions.total);
      });
  }

  show(tab: Tab): void {
    this.tab.set(tab);
    this.editing.set(false);
    this.closing.set(false);
    this.error.set('');
  }

  edit(): void {
    this.editing.set(true);
  }

  cancelEdit(): void {
    this.editing.set(false);
  }

  save(changes: ClientInput): void {
    const client = this.client()!;
    if (!Object.keys(changes).length) {
      this.editing.set(false);
      return;
    }
    this.change(this.api.updateClient(client.id, changes), () => {
      this.editing.set(false);
      this.toasts.show('Saved.');
    });
  }

  askToClose(): void {
    this.reason.reset();
    this.closing.set(true);
  }

  keepOpen(): void {
    this.closing.set(false);
  }

  close(): void {
    const before = this.client()!;
    const reason = this.reason.value.trim();
    if (!reason) {
      this.error.set('Say why the file is being closed.');
      return;
    }
    this.change(this.api.closeClient(before.id, reason), () => {
      this.closing.set(false);
      this.toasts.show('File closed.', () => this.undoClose(before));
    });
  }

  reopen(): void {
    this.change(this.api.reopenClient(this.client()!.id), () => this.toasts.show('File reopened.'));
  }

  moreSessions(): void {
    this.api.sessions(this.id(), this.sessionPage + 1).subscribe({
      next: (list) => {
        this.sessionPage += 1;
        this.sessions.update((items) => [...items, ...list.items]);
      },
      error: (failure: unknown) => this.error.set(errorMessage(failure)),
    });
  }

  private undoClose(before: Client): void {
    // Reopening makes a file active, so put back a status that was something else.
    const restored = this.api
      .reopenClient(before.id)
      .pipe(
        switchMap((client) =>
          before.status === 'active'
            ? of(client)
            : this.api.updateClient(before.id, { status: before.status }),
        ),
      );
    restored.subscribe({
      next: (client) => this.received(client),
      error: (failure: unknown) => this.toasts.show(errorMessage(failure)),
    });
  }

  private change(request: Observable<Client>, done: () => void): void {
    if (this.busy()) {
      return;
    }
    this.busy.set(true);
    this.error.set('');
    request.subscribe({
      next: (client) => {
        this.busy.set(false);
        this.received(client);
        done();
      },
      error: (failure: unknown) => {
        this.busy.set(false);
        this.error.set(errorMessage(failure));
      },
    });
  }

  private received(client: Client): void {
    // Another file may have been opened while the request was under way.
    if (client.id === this.id()) {
      this.client.set(client);
    }
    this.changes.announce();
  }

  private reset(): void {
    this.client.set(null);
    this.sessions.set([]);
    this.sessionCount.set(0);
    this.sessionPage = 1;
    this.busy.set(false);
    this.show('Overview');
  }
}
