import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { errorMessage } from '../core/api-error';
import { AuthStore } from '../core/auth.store';

@Component({
  selector: 'app-code-page',
  imports: [ReactiveFormsModule, RouterLink],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <main class="narrow">
      <img
        src="assets/images/brand/logo.webp"
        class="auth-logo"
        alt="Phoenix Psychological Services"
      />
      <h1>Enter your code</h1>
      <form class="card customCard" [formGroup]="form" (ngSubmit)="verify()">
        @if (error()) {
          <p class="alert alert-danger" role="alert">{{ error() }}</p>
        }
        <label class="field">
          <span>{{
            recovery() ? 'Recovery code' : '6-digit code from your authenticator app'
          }}</span>
          <input
            class="form-control"
            type="text"
            formControlName="code"
            autocomplete="one-time-code"
            autocapitalize="off"
            spellcheck="false"
            [attr.inputmode]="recovery() ? 'text' : 'numeric'"
          />
        </label>
        <label class="check">
          <input class="form-check-input" type="checkbox" formControlName="trust" />
          Trust this device for 30 days
        </label>
        <button type="submit" class="btn btn-phoenix w-100" [disabled]="busy()">Continue</button>
      </form>
      <p>
        <button type="button" class="btn btn-phoenix-outline w-100" (click)="switchKind()">
          {{ recovery() ? 'Use the authenticator app' : 'Use a recovery code' }}
        </button>
      </p>
      <p><a routerLink="/admin/login">Back to sign in</a></p>
    </main>
  `,
})
export class CodePageComponent {
  private readonly auth = inject(AuthStore);
  private readonly router = inject(Router);
  protected readonly busy = signal(false);
  protected readonly error = signal('');
  protected readonly recovery = signal(false);
  readonly form = inject(FormBuilder).nonNullable.group({
    code: ['', Validators.required],
    trust: [false],
  });

  switchKind(): void {
    this.recovery.update((value) => !value);
    this.form.controls.code.reset();
    this.error.set('');
  }

  verify(): void {
    const { code, trust } = this.form.getRawValue();
    if (!code.trim()) {
      this.error.set('Enter the code.');
      return;
    }
    if (this.busy()) {
      return;
    }
    this.busy.set(true);
    this.error.set('');
    // Authenticator apps often show the six digits as two groups.
    const typed = this.recovery() ? code.trim() : code.replace(/\s/g, '');
    this.auth.verifyCode(typed, trust).subscribe({
      next: () => void this.router.navigateByUrl('/admin'),
      error: (failure: unknown) => {
        this.busy.set(false);
        this.form.controls.code.reset();
        this.error.set(errorMessage(failure));
      },
    });
  }
}
