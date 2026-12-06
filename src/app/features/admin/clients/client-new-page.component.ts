import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { errorMessage } from '../core/api-error';
import { ApiService } from '../core/api.service';
import { ClientChanges } from '../core/clients.store';
import { ClientInput } from '../core/models';
import { ToastService } from '../core/toast.service';
import { ClientFormComponent } from './client-form.component';

@Component({
  selector: 'app-client-new-page',
  imports: [ClientFormComponent, RouterLink],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <p><a class="back" routerLink="/admin/clients">← Clients</a></p>
    <h1>New client</h1>
    @if (error()) {
      <p class="alert alert-danger" role="alert">{{ error() }}</p>
    }
    <div class="card customCard">
      <app-client-form submitLabel="Add client" [busy]="busy()" (save)="create($event)" />
    </div>
  `,
})
export class ClientNewPageComponent {
  private readonly api = inject(ApiService);
  private readonly router = inject(Router);
  private readonly changes = inject(ClientChanges);
  private readonly toasts = inject(ToastService);
  protected readonly busy = signal(false);
  protected readonly error = signal('');

  create(data: ClientInput): void {
    this.busy.set(true);
    this.error.set('');
    this.api.createClient(data).subscribe({
      next: (client) => {
        this.changes.announce();
        this.toasts.show('Client added.');
        void this.router.navigate(['/admin/clients', client.id]);
      },
      error: (failure: unknown) => {
        this.busy.set(false);
        this.error.set(errorMessage(failure));
      },
    });
  }
}
