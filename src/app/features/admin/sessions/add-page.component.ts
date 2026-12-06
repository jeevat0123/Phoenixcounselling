import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  input,
  signal,
  untracked,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Router, RouterLink } from '@angular/router';
import {
  EMPTY,
  Subject,
  catchError,
  debounceTime,
  distinctUntilChanged,
  map,
  startWith,
  switchMap,
} from 'rxjs';
import { errorMessage } from '../core/api-error';
import { ApiService } from '../core/api.service';
import { ClientChanges } from '../core/clients.store';
import { ClientSummary, SessionInput } from '../core/models';
import { ToastService } from '../core/toast.service';
import { SessionFormComponent } from './session-form.component';
import { todaysSession } from './todays-note';

const SEARCH_DELAY_MS = 300;

/** "Quick note" and "New session": choose the client, then write or book. */
@Component({
  selector: 'app-add-page',
  imports: [RouterLink, SessionFormComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <h1>{{ heading() }}</h1>
    @if (error()) {
      <p class="alert alert-danger" role="alert">{{ error() }}</p>
    }
    @if (chosen(); as c) {
      <p>
        <strong class="client-name">{{ c.full_name }}</strong>
        <span class="muted ms-2">{{ c.code }}</span>
      </p>
      @if (kind() === 'session') {
        <div class="card customCard">
          <app-session-form submitLabel="Add session" [busy]="busy()" (save)="book($event)" />
        </div>
        <a class="back" [routerLink]="['/admin/clients', c.id]">Cancel</a>
      } @else {
        <p class="muted">Opening today's note…</p>
      }
    } @else if (!client()) {
      <label class="field">
        <span>Which client?</span>
        <input
          #box
          class="form-control"
          type="text"
          inputmode="search"
          placeholder="Search name, phone or code"
          autocomplete="off"
          (input)="typed.next(box.value)"
        />
      </label>
      <div class="d-grid gap-2">
        @for (row of rows(); track row.id) {
          <button type="button" class="btn btn-phoenix-outline" (click)="choose(row)">
            <span class="client-name">{{ row.full_name }}</span>
            <small class="muted ms-2">{{ row.code }}</small>
          </button>
        } @empty {
          <p class="muted">No client found.</p>
        }
      </div>
    }
  `,
  styles: `
    :host {
      display: block;
      max-width: 32rem;
    }
  `,
})
export class AddPageComponent {
  /** From the route. */
  readonly kind = input<'note' | 'session'>('note');
  /** From the address, when the client is already known. */
  readonly client = input<string>();

  private readonly api = inject(ApiService);
  private readonly router = inject(Router);
  private readonly changes = inject(ClientChanges);
  private readonly toasts = inject(ToastService);

  protected readonly heading = computed(() =>
    this.kind() === 'session' ? 'New session' : 'Quick note',
  );
  protected readonly rows = signal<ClientSummary[]>([]);
  protected readonly chosen = signal<ClientSummary | null>(null);
  protected readonly busy = signal(false);
  protected readonly error = signal('');
  protected readonly typed = new Subject<string>();

  constructor() {
    this.typed
      .pipe(
        debounceTime(SEARCH_DELAY_MS),
        map((text) => text.trim()),
        startWith(''),
        distinctUntilChanged(),
        switchMap((q) =>
          this.api.clients(q ? { q } : { status: 'active' }).pipe(
            catchError((failure: unknown) => {
              this.error.set(errorMessage(failure));
              return EMPTY;
            }),
          ),
        ),
        takeUntilDestroyed(),
      )
      .subscribe((list) => this.rows.set(list.items.filter((row) => row.status !== 'closed')));
    // The same screen stays when the ＋ button is used on it again.
    effect(() => {
      const id = this.client();
      this.kind();
      untracked(() => {
        this.chosen.set(null);
        this.busy.set(false);
        this.error.set('');
        if (id) {
          this.api.client(id).subscribe({
            next: (client) => this.choose(client),
            error: (failure: unknown) => this.error.set(errorMessage(failure)),
          });
        }
      });
    });
  }

  choose(client: ClientSummary): void {
    this.chosen.set(client);
    this.error.set('');
    if (this.kind() === 'note') {
      todaysSession(this.api, client.id).subscribe({
        next: (session) => {
          this.changes.announce();
          // Going back should not add another note.
          void this.router.navigate(['/admin/sessions', session.id], { replaceUrl: true });
        },
        error: (failure: unknown) => {
          this.chosen.set(null);
          this.error.set(errorMessage(failure));
        },
      });
    }
  }

  book(data: SessionInput): void {
    const client = this.chosen()!;
    this.busy.set(true);
    this.error.set('');
    this.api.createSession(client.id, data).subscribe({
      next: () => {
        this.changes.announce();
        this.toasts.show('Session added.');
        void this.router.navigate(['/admin/clients', client.id], { replaceUrl: true });
      },
      error: (failure: unknown) => {
        this.busy.set(false);
        this.error.set(errorMessage(failure));
      },
    });
  }
}
