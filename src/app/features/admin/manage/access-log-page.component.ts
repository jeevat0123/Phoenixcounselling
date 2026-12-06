import { DatePipe } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  OnChanges,
  OnInit,
  inject,
  input,
  signal,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { EMPTY, Subject, catchError, switchMap, tap } from 'rxjs';
import { errorMessage } from '../core/api-error';
import { ApiService } from '../core/api.service';
import { deviceName } from '../core/device-name';
import { Account, AuditEntry } from '../core/models';
import { PRACTICE_ZONE } from '../shared/labels';
import { ACTION_LABELS, describeDetail } from './audit-labels';

/** The access log, newest first. For the admin. */
@Component({
  selector: 'app-access-log-page',
  imports: [DatePipe, ReactiveFormsModule, RouterLink],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <p><a class="back" routerLink="/admin/more">← More</a></p>
    <h1>Access log</h1>

    @if (client()) {
      <p>
        Showing one client file only.
        <a class="back" routerLink="/admin/more/log">Show everything</a>
      </p>
    }
    <form class="filters" [formGroup]="filters">
      <label class="field">
        <span>Who</span>
        <select class="form-select" formControlName="user_id">
          <option value="">Anyone</option>
          @for (account of accounts(); track account.id) {
            <option [value]="account.id">{{ account.full_name }}</option>
          }
        </select>
      </label>
      <label class="field">
        <span>What</span>
        <select class="form-select" formControlName="action">
          <option value="">Anything</option>
          @for (item of actions; track item[0]) {
            <option [value]="item[0]">{{ item[1] }}</option>
          }
        </select>
      </label>
      <label class="field">
        <span>From</span>
        <input class="form-control" type="date" formControlName="date_from" />
      </label>
      <label class="field">
        <span>To</span>
        <input class="form-control" type="date" formControlName="date_to" />
      </label>
    </form>

    @if (error()) {
      <p class="alert alert-danger" role="alert">{{ error() }}</p>
    }
    <ul class="entries">
      @for (entry of entries(); track entry.id) {
        <li>
          <strong>{{ labels[entry.action] || entry.action }}</strong>
          <span class="muted">{{ entry.at | date: 'd MMM y, h:mm:ss a' : zone }}</span>
          <div>
            {{ who(entry) }}
            @if (entry.client_id) {
              @if (entry.client_name) {
                ·
                <a [routerLink]="['/admin/clients', entry.client_id]">
                  {{ entry.client_code }}
                  <span class="client-name">{{ entry.client_name }}</span>
                </a>
              } @else {
                · deleted client
              }
            } @else if (entry.entity_type === 'user' && entry.entity_id !== entry.user_id) {
              · account of {{ nameOf(entry.entity_id) }}
            }
          </div>
          <small class="muted">
            @if (describe(entry.detail); as text) {
              {{ text }} ·
            }
            {{ entry.ip || 'no address' }} · {{ device(entry.user_agent || 'Unknown device') }}
          </small>
        </li>
      }
    </ul>
    @if (loading()) {
      <p class="muted">Loading…</p>
    } @else if (!entries().length && !error()) {
      <p class="muted">Nothing matches.</p>
    }
    @if (entries().length < total() && !loading()) {
      <button type="button" class="btn btn-phoenix-outline w-100" (click)="more()">
        Show more
      </button>
    }
  `,
  styles: `
    :host {
      display: block;
      max-width: 48rem;
    }
    .filters {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      column-gap: 0.75rem;
    }
    .entries {
      padding: 0;
      list-style: none;
    }
    li {
      padding: 0.75rem 1rem;
      margin-bottom: 0.5rem;
      border-radius: 16px;
      background: var(--color-card);
      overflow-wrap: anywhere;
    }
    strong + .muted {
      margin-left: 0.5rem;
    }
    small {
      display: block;
    }
  `,
})
export class AccessLogPageComponent implements OnChanges, OnInit {
  /** From the address: only this client's entries. */
  readonly client = input<string>();

  private readonly api = inject(ApiService);

  protected readonly labels = ACTION_LABELS;
  protected readonly actions = Object.entries(ACTION_LABELS);
  protected readonly zone = PRACTICE_ZONE;
  protected readonly describe = describeDetail;
  protected readonly device = deviceName;
  protected readonly accounts = signal<Account[]>([]);
  protected readonly entries = signal<AuditEntry[]>([]);
  protected readonly total = signal(0);
  protected readonly loading = signal(true);
  protected readonly error = signal('');
  readonly filters = inject(FormBuilder).nonNullable.group({
    user_id: [''],
    action: [''],
    date_from: [''],
    date_to: [''],
  });

  private page = 1;
  private readonly requests = new Subject<number>();

  constructor() {
    this.requests
      .pipe(
        tap((page) => {
          this.loading.set(true);
          this.error.set('');
          if (page === 1) {
            this.entries.set([]);
            this.total.set(0);
          }
        }),
        switchMap((page) =>
          this.api
            .accessLog({ ...this.filters.getRawValue(), client_id: this.client(), page })
            .pipe(
              tap((list) => {
                this.page = page;
                this.entries.update((entries) => [...entries, ...list.items]);
                this.total.set(list.total);
                this.loading.set(false);
              }),
              catchError((failure: unknown) => {
                this.error.set(errorMessage(failure));
                this.loading.set(false);
                return EMPTY;
              }),
            ),
        ),
        takeUntilDestroyed(),
      )
      .subscribe();
    this.filters.valueChanges.pipe(takeUntilDestroyed()).subscribe(() => this.requests.next(1));
  }

  ngOnInit(): void {
    this.api.accounts().subscribe({
      next: (list) => this.accounts.set(list.items),
      error: (failure: unknown) => this.error.set(errorMessage(failure)),
    });
  }

  /** Runs at the start, and again when "Show everything" changes only the address. */
  ngOnChanges(): void {
    this.requests.next(1);
  }

  more(): void {
    this.requests.next(this.page + 1);
  }

  who(entry: AuditEntry): string {
    if (entry.user_name) {
      return entry.user_name;
    }
    return entry.user_agent === 'command line' ? 'Command line' : 'Not signed in';
  }

  nameOf(id: string | null): string {
    return this.accounts().find((account) => account.id === id)?.full_name ?? 'someone';
  }
}
