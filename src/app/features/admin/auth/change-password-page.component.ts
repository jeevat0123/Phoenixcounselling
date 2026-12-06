import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { Router } from '@angular/router';
import { AuthStore } from '../core/auth.store';
import { SessionService } from '../core/session.service';
import { PasswordFormComponent } from '../shared/password-form.component';

/** Shown until a temporary password has been replaced. */
@Component({
  selector: 'app-change-password-page',
  imports: [PasswordFormComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <main class="narrow">
      <img
        src="assets/images/brand/logo.webp"
        class="auth-logo"
        alt="Phoenix Psychological Services"
      />
      <h1>Choose your own password</h1>
      <p>You signed in with a temporary password. Replace it to continue.</p>
      <div class="card customCard">
        <app-password-form currentLabel="Temporary password" (changed)="done()" />
      </div>
      <button type="button" class="btn btn-phoenix-outline w-100" (click)="session.signOut()">
        Sign out
      </button>
    </main>
  `,
})
export class ChangePasswordPageComponent {
  private readonly auth = inject(AuthStore);
  private readonly router = inject(Router);
  protected readonly session = inject(SessionService);

  done(): void {
    this.auth.refresh().subscribe(() => void this.router.navigateByUrl('/admin'));
  }
}
