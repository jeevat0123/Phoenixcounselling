import { DatePipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, OnInit, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { errorMessage } from '../core/api-error';
import { ApiService } from '../core/api.service';
import { AuthStore } from '../core/auth.store';
import { deviceName } from '../core/device-name';
import { TrustedDevice } from '../core/models';
import { PrivacyService } from '../core/privacy.service';
import { SessionService } from '../core/session.service';
import { ToastService } from '../core/toast.service';
import { PasswordFormComponent } from '../shared/password-form.component';

@Component({
  selector: 'app-more-page',
  imports: [DatePipe, PasswordFormComponent, RouterLink],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './more-page.component.html',
  styles: `
    ul {
      margin: 0;
      padding: 0;
      list-style: none;
    }
    li {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 0.75rem;
      padding: 0.5rem 0;
      border-top: 1px solid var(--color-line);
    }
    summary {
      min-height: 44px;
      padding-top: 0.6rem;
      font-weight: 600;
      cursor: pointer;
    }
  `,
})
export class MorePageComponent implements OnInit {
  private readonly api = inject(ApiService);
  private readonly toasts = inject(ToastService);
  protected readonly auth = inject(AuthStore);
  protected readonly privacy = inject(PrivacyService);
  protected readonly session = inject(SessionService);

  protected readonly devices = signal<TrustedDevice[]>([]);
  protected readonly error = signal('');
  protected readonly deviceName = deviceName;

  ngOnInit(): void {
    this.auth.refresh().subscribe({ error: () => undefined });
    this.loadDevices();
  }

  remove(device: TrustedDevice): void {
    this.api.removeDevice(device.id).subscribe({
      next: () => {
        this.toasts.show('That device will be asked for a code again.');
        this.loadDevices();
      },
      error: (failure: unknown) => this.error.set(errorMessage(failure)),
    });
  }

  passwordChanged(): void {
    this.toasts.show('Password changed. Other devices have been signed out.');
    this.loadDevices();
  }

  private loadDevices(): void {
    this.api.devices().subscribe({
      next: (list) => {
        this.error.set('');
        this.devices.set(list.items);
      },
      error: (failure: unknown) => this.error.set(errorMessage(failure)),
    });
  }
}
