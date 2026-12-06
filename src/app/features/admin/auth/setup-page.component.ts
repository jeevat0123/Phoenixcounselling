import { ChangeDetectionStrategy, Component, OnInit, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { DomSanitizer, SafeUrl } from '@angular/platform-browser';
import { Router, RouterLink } from '@angular/router';
import { toDataURL } from 'qrcode';
import { errorMessage } from '../core/api-error';
import { ApiService } from '../core/api.service';
import { AuthStore } from '../core/auth.store';
import { RecoveryCodesComponent } from './recovery-codes.component';

/** First sign-in: link an authenticator app, then keep the recovery codes. */
@Component({
  selector: 'app-setup-page',
  imports: [ReactiveFormsModule, RouterLink, RecoveryCodesComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <main class="narrow">
      <img
        src="assets/images/brand/logo.webp"
        class="auth-logo"
        alt="Phoenix Psychological Services"
      />
      @if (codes(); as list) {
        <app-recovery-codes [codes]="list" (done)="finish()" />
      } @else {
        <h1>Set up your authenticator</h1>
        <div class="card customCard">
          <ol>
            <li>Install an authenticator app on your phone, such as Google Authenticator.</li>
            <li>In the app, add an account and scan this code.</li>
            <li>Type the 6-digit number the app shows.</li>
          </ol>
          @if (qr()) {
            <img class="qr" [src]="qr()" alt="QR code for your authenticator app" />
            <details>
              <summary>Cannot scan? Type this key instead</summary>
              <p class="key">{{ key() }}</p>
              <p><a [href]="link()">Or open it in an app on this device</a></p>
            </details>
          }
          <form [formGroup]="form" (ngSubmit)="confirm()">
            @if (error()) {
              <p class="alert alert-danger" role="alert">{{ error() }}</p>
            }
            <label class="field">
              <span>6-digit code</span>
              <input
                class="form-control"
                type="text"
                formControlName="code"
                inputmode="numeric"
                autocomplete="one-time-code"
              />
            </label>
            <button type="submit" class="btn btn-phoenix w-100" [disabled]="busy() || !qr()">
              Confirm
            </button>
          </form>
        </div>
        <p><a routerLink="/admin/login">Back to sign in</a></p>
      }
    </main>
  `,
  styles: `
    ol {
      padding-left: 1.25rem;
    }
    .qr {
      display: block;
      width: min(220px, 100%);
      margin: 0 auto 1rem;
    }
    summary {
      min-height: 44px;
      cursor: pointer;
    }
    .key {
      font-family: ui-monospace, monospace;
      overflow-wrap: anywhere;
    }
    form {
      margin-top: 1rem;
    }
  `,
})
export class SetupPageComponent implements OnInit {
  private readonly api = inject(ApiService);
  private readonly auth = inject(AuthStore);
  private readonly router = inject(Router);
  private readonly sanitizer = inject(DomSanitizer);

  protected readonly qr = signal('');
  protected readonly key = signal('');
  protected readonly link = signal<SafeUrl>('');
  protected readonly busy = signal(false);
  protected readonly error = signal('');
  readonly codes = signal<string[] | null>(null);
  readonly form = inject(FormBuilder).nonNullable.group({ code: ['', Validators.required] });

  ngOnInit(): void {
    this.api.startSetup().subscribe({
      next: ({ otpauth_uri }) => {
        this.key.set(new URL(otpauth_uri).searchParams.get('secret') ?? '');
        // Angular does not know the otpauth: scheme, so say that this address is safe.
        if (otpauth_uri.startsWith('otpauth://')) {
          this.link.set(this.sanitizer.bypassSecurityTrustUrl(otpauth_uri));
        }
        // Drawn here in the browser: the secret is never sent to a QR code service.
        void toDataURL(otpauth_uri, { margin: 1, width: 440 }).then((image) => this.qr.set(image));
      },
      error: (failure: unknown) => this.error.set(errorMessage(failure)),
    });
  }

  confirm(): void {
    const code = this.form.getRawValue().code.replace(/\s/g, '');
    if (!code) {
      this.error.set('Enter the code from the app.');
      return;
    }
    if (this.busy()) {
      return;
    }
    this.busy.set(true);
    this.error.set('');
    this.auth.confirmSetup(code).subscribe({
      next: (codes) => this.codes.set(codes),
      error: (failure: unknown) => {
        this.busy.set(false);
        this.form.reset();
        this.error.set(errorMessage(failure));
      },
    });
  }

  finish(): void {
    this.codes.set(null);
    void this.router.navigateByUrl('/admin');
  }
}
