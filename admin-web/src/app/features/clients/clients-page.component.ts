import { DatePipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, OnInit, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Router, RouterLink, RouterLinkActive, RouterOutlet, NavigationEnd } from '@angular/router';
import { EMPTY, Subject, catchError, debounceTime, filter, switchMap } from 'rxjs';
import { errorMessage } from '../../core/api-error';
import { ApiService } from '../../core/api.service';
import { ClientChanges } from '../../core/clients.store';
import { ClientQuery, ClientRow } from '../../core/models';
import { PRACTICE_ZONE, STATUS_LABELS } from '../../shared/labels';

export const FILTERS: { id: string; label: string; query: ClientQuery }[] = [
  { id: 'active', label: 'Active', query: { status: 'active' } },
  { id: 'enquiry', label: 'Enquiries', query: { status: 'enquiry' } },
  { id: 'paused', label: 'Paused', query: { status: 'paused' } },
  { id: 'closed', label: 'Closed', query: { status: 'closed' } },
  { id: 'flagged', label: '⚠️ Flagged', query: { flagged: true } },
  { id: 'all', label: 'All', query: {} },
];

export const SEARCH_DELAY_MS = 300;

/** The client list. On a laptop it stays on the left while a file is open on the right. */
@Component({
  selector: 'app-clients-page',
  imports: [DatePipe, RouterLink, RouterLinkActive, RouterOutlet],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './clients-page.component.html',
  styleUrl: './clients-page.component.css',
})
export class ClientsPageComponent implements OnInit {
  private readonly api = inject(ApiService);
  private readonly router = inject(Router);

  protected readonly filters = FILTERS;
  protected readonly statuses = STATUS_LABELS;
  protected readonly zone = PRACTICE_ZONE;
  protected readonly active = signal('active');
  protected readonly term = signal('');
  protected readonly rows = signal<ClientRow[]>([]);
  protected readonly total = signal(0);
  protected readonly loading = signal(true);
  protected readonly error = signal('');
  /** Whether a file or the new client form is open beside (or instead of) the list. */
  protected readonly detailOpen = signal(false);

  private page = 1;
  private readonly requests = new Subject<number>();
  private readonly typed = new Subject<string>();

  constructor() {
    // switchMap drops the answer to an older search when a newer one is under way.
    this.requests
      .pipe(
        switchMap((page) => {
          this.loading.set(true);
          const chosen = FILTERS.find((item) => item.id === this.active())!;
          // A search looks through every file, whichever chip is chosen.
          const query = this.term() ? { q: this.term() } : chosen.query;
          return this.api.clients({ ...query, page }).pipe(
            switchMap((list) => {
              this.page = page;
              this.rows.update((rows) => (page === 1 ? list.items : [...rows, ...list.items]));
              this.total.set(list.total);
              this.error.set('');
              this.loading.set(false);
              return EMPTY;
            }),
            catchError((failure: unknown) => {
              this.error.set(errorMessage(failure));
              this.loading.set(false);
              return EMPTY;
            }),
          );
        }),
        takeUntilDestroyed(),
      )
      .subscribe();
    this.typed.pipe(debounceTime(SEARCH_DELAY_MS), takeUntilDestroyed()).subscribe((term) => {
      this.term.set(term.trim());
      this.requests.next(1);
    });
    inject(ClientChanges)
      .changes.pipe(takeUntilDestroyed())
      .subscribe(() => this.requests.next(1));
    this.router.events
      .pipe(
        filter((event) => event instanceof NavigationEnd),
        takeUntilDestroyed(),
      )
      .subscribe(() => this.checkDetail());
  }

  ngOnInit(): void {
    this.checkDetail();
    this.requests.next(1);
  }

  search(text: string): void {
    this.typed.next(text);
  }

  choose(id: string): void {
    this.active.set(id);
    this.requests.next(1);
  }

  more(): void {
    this.requests.next(this.page + 1);
  }

  private checkDetail(): void {
    this.detailOpen.set(/^\/clients\/[^/?]+/.test(this.router.url));
  }
}
