import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router } from '@angular/router';
import { errorMessage } from '../core/api-error';
import { AuthStore } from '../core/auth.store';

@Component({
  selector: 'app-login-page',
  imports: [ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <main class="narrow">
      <img
        src="assets/images/brand/logo.webp"
        class="auth-logo"
        alt="Phoenix Psychological Services"
      />
      <h1>Staff sign in</h1>
      <form class="card customCard" [formGroup]="form" (ngSubmit)="signIn()">
        @if (error()) {
          <p class="alert alert-danger" role="alert">{{ error() }}</p>
        }
        <label class="field">
          <span>Email</span>
          <input
            class="form-control"
            type="email"
            formControlName="email"
            autocomplete="username"
          />
        </label>
        <label class="field">
          <span>Password</span>
          <input
            class="form-control"
            type="password"
            formControlName="password"
            autocomplete="current-password"
          />
        </label>
        <button type="submit" class="btn btn-phoenix w-100" [disabled]="busy()">Sign in</button>
      </form>
    </main>
  `,
})
export class LoginPageComponent {
  private readonly auth = inject(AuthStore);
  private readonly router = inject(Router);
  protected readonly busy = signal(false);
  protected readonly error = signal('');
  readonly form = inject(FormBuilder).nonNullable.group({
    email: ['', Validators.required],
    password: ['', Validators.required],
  });

  signIn(): void {
    if (this.form.invalid) {
      this.error.set('Enter your email and password.');
      return;
    }
    if (this.busy()) {
      return;
    }
    this.busy.set(true);
    this.error.set('');
    const { email, password } = this.form.getRawValue();
    this.auth.signIn(email, password).subscribe({
      next: (result) => {
        let target = '/admin';
        if (result.mfa_required) {
          target = result.mfa_setup_required ? '/admin/mfa/setup' : '/admin/mfa';
        }
        void this.router.navigateByUrl(target);
      },
      error: (failure: unknown) => {
        this.busy.set(false);
        this.form.controls.password.reset();
        this.error.set(errorMessage(failure));
      },
    });
  }
}
