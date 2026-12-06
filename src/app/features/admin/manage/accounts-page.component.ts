import { DatePipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, OnInit, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { errorMessage } from '../core/api-error';
import { ApiService } from '../core/api.service';
import { AuthStore } from '../core/auth.store';
import { Account, AccountChange, Role } from '../core/models';
import { ToastService } from '../core/toast.service';
import { DialogComponent } from '../shared/dialog.component';
import { PRACTICE_ZONE, ROLE_LABELS } from '../shared/labels';

interface Asked {
  account: Account;
  kind: 'disable' | 'authenticator';
}

/** Who can sign in. For the admin. */
@Component({
  selector: 'app-accounts-page',
  imports: [DatePipe, DialogComponent, ReactiveFormsModule, RouterLink],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <p><a class="back" routerLink="/admin/more">← More</a></p>
    <h1>Accounts</h1>
    @if (error()) {
      <p class="alert alert-danger" role="alert">{{ error() }}</p>
    }

    @if (made(); as m) {
      <section class="card customCard made">
        <h2>Account made for {{ m.name }}</h2>
        <p>
          Give them this temporary password. <strong>It is shown only now.</strong> At their first
          sign-in they set up an authenticator and choose their own password.
        </p>
        <p class="secret">{{ m.password }}</p>
        <div class="d-grid gap-2">
          <button type="button" class="btn btn-phoenix-outline" (click)="copy(m.password)">
            Copy
          </button>
          <button type="button" class="btn btn-phoenix" (click)="done()">
            I have passed it on
          </button>
        </div>
      </section>
    }

    @for (account of accounts(); track account.id) {
      <section class="card customCard account">
        <h2>{{ account.full_name }}</h2>
        <p class="email">{{ account.email }} · {{ roles[account.role] }}</p>
        <p class="muted">
          @if (!account.is_active) {
            Disabled
          } @else if (account.must_change_password) {
            Has a temporary password
          } @else if (!account.mfa_enabled) {
            No authenticator yet
          } @else if (account.last_login_at) {
            Last signed in {{ account.last_login_at | date: 'd MMM y, h:mm a' : zone }}
          } @else {
            Not signed in yet
          }
        </p>
        @if (account.id === auth.me()?.id) {
          <p class="muted">This is you. Use the command line to change your own account.</p>
        } @else {
          <div class="d-flex flex-wrap gap-2">
            @if (account.is_active) {
              <button
                type="button"
                class="btn btn-phoenix-outline"
                (click)="ask(account, 'disable')"
              >
                Disable
              </button>
            } @else {
              <button type="button" class="btn btn-phoenix-outline" (click)="enable(account)">
                Enable
              </button>
            }
            <button
              type="button"
              class="btn btn-phoenix-outline"
              (click)="ask(account, 'authenticator')"
            >
              Reset authenticator
            </button>
          </div>
        }
      </section>
    }

    @if (adding()) {
      <form class="card customCard" [formGroup]="form" (ngSubmit)="create()">
        <h2>New account</h2>
        <label class="field">
          <span>Name</span>
          <input class="form-control" type="text" formControlName="full_name" autocomplete="off" />
        </label>
        <label class="field">
          <span>Email</span>
          <input class="form-control" type="email" formControlName="email" autocomplete="off" />
        </label>
        <label class="field">
          <span>Role</span>
          <select class="form-select" formControlName="role">
            <option value="counsellor">Counsellor: clients, sessions and notes</option>
            <option value="admin">Admin: everything, including accounts</option>
          </select>
        </label>
        <div class="d-grid gap-2">
          <button type="submit" class="btn btn-phoenix" [disabled]="busy()">Create account</button>
          <button type="button" class="btn btn-phoenix-outline" (click)="showForm(false)">
            Cancel
          </button>
        </div>
      </form>
    } @else {
      <button type="button" class="btn btn-phoenix w-100" (click)="showForm(true)">
        New account
      </button>
    }

    @if (asked(); as a) {
      <app-dialog
        [heading]="a.kind === 'disable' ? 'Disable this account?' : 'Reset the authenticator?'"
        (dismissed)="dropQuestion()"
      >
        @if (a.kind === 'disable') {
          <p>{{ a.account.full_name }} is signed out at once and cannot sign in until enabled.</p>
        } @else {
          <p>
            {{ a.account.full_name }} is signed out everywhere and sets up an authenticator again at
            the next sign-in. Do this only when you know who is asking: until it is set up, their
            password alone is enough to do it.
          </p>
        }
        <div class="d-grid gap-2">
          <button type="button" class="btn btn-phoenix" (click)="confirm()">
            {{ a.kind === 'disable' ? 'Disable' : 'Reset' }}
          </button>
          <button type="button" class="btn btn-phoenix-outline" (click)="dropQuestion()">
            Cancel
          </button>
        </div>
      </app-dialog>
    }
  `,
  styles: `
    :host {
      display: block;
      max-width: 36rem;
    }
    .email,
    .secret {
      overflow-wrap: anywhere;
    }
    .secret {
      font-family: ui-monospace, monospace;
      font-size: 1.25rem;
    }
    .card.made {
      border: 2px solid var(--color-primary);
    }
  `,
})
export class AccountsPageComponent implements OnInit {
  private readonly api = inject(ApiService);
  private readonly toasts = inject(ToastService);
  protected readonly auth = inject(AuthStore);

  protected readonly roles = ROLE_LABELS;
  protected readonly zone = PRACTICE_ZONE;
  protected readonly accounts = signal<Account[]>([]);
  protected readonly error = signal('');
  protected readonly busy = signal(false);
  protected readonly adding = signal(false);
  protected readonly asked = signal<Asked | null>(null);
  /** The temporary password, held only until it has been passed on. */
  protected readonly made = signal<{ name: string; password: string } | null>(null);
  readonly form = inject(FormBuilder).nonNullable.group({
    full_name: ['', Validators.required],
    email: ['', Validators.required],
    role: ['counsellor' as Role],
  });

  ngOnInit(): void {
    this.load();
  }

  showForm(open: boolean): void {
    this.adding.set(open);
    this.error.set('');
    this.form.reset();
  }

  create(): void {
    const data = this.form.getRawValue();
    if (!data.full_name.trim() || !data.email.trim()) {
      this.error.set('Enter the name and the email.');
      return;
    }
    if (this.busy()) {
      return;
    }
    this.busy.set(true);
    this.error.set('');
    this.api.createAccount(data).subscribe({
      next: ({ user, temporary_password }) => {
        this.busy.set(false);
        this.showForm(false);
        this.made.set({ name: user.full_name, password: temporary_password });
        this.load();
      },
      error: (failure: unknown) => {
        this.busy.set(false);
        this.error.set(errorMessage(failure));
      },
    });
  }

  copy(password: string): void {
    navigator.clipboard.writeText(password).then(
      () => this.toasts.show('Copied.'),
      () => this.toasts.show('Could not copy. Type it out instead.'),
    );
  }

  done(): void {
    this.made.set(null);
  }

  ask(account: Account, kind: Asked['kind']): void {
    this.asked.set({ account, kind });
  }

  dropQuestion(): void {
    this.asked.set(null);
  }

  confirm(): void {
    const { account, kind } = this.asked()!;
    this.asked.set(null);
    if (kind === 'disable') {
      this.change(account, { is_active: false }, 'Account disabled.');
    } else {
      this.change(account, { reset_mfa: true }, 'Authenticator reset.');
    }
  }

  enable(account: Account): void {
    this.change(account, { is_active: true }, 'Account enabled.');
  }

  private change(account: Account, change: AccountChange, done: string): void {
    this.error.set('');
    this.api.changeAccount(account.id, change).subscribe({
      next: () => {
        this.toasts.show(done);
        this.load();
      },
      error: (failure: unknown) => this.error.set(errorMessage(failure)),
    });
  }

  private load(): void {
    this.api.accounts().subscribe({
      next: (list) => this.accounts.set(list.items),
      error: (failure: unknown) => this.error.set(errorMessage(failure)),
    });
  }
}
