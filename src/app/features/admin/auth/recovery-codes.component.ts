import { ChangeDetectionStrategy, Component, inject, input, output, signal } from '@angular/core';
import { ToastService } from '../core/toast.service';

@Component({
  selector: 'app-recovery-codes',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <h1>Save your recovery codes</h1>
    <div class="card customCard">
      <p>
        If you lose your phone, each of these signs you in once.
        <strong>They are shown only now.</strong> Write them down or keep them in a password
        manager.
      </p>
      <ul>
        @for (code of codes(); track code) {
          <li>{{ code }}</li>
        }
      </ul>
      <p>
        <button type="button" class="btn btn-phoenix-outline w-100" (click)="copy()">
          Copy all
        </button>
      </p>
      <label class="check">
        <input
          class="form-check-input"
          type="checkbox"
          [checked]="saved()"
          (change)="saved.set(!saved())"
        />
        I have saved these codes
      </label>
      <button
        type="button"
        class="btn btn-phoenix w-100"
        [disabled]="!saved()"
        (click)="done.emit()"
      >
        Continue
      </button>
    </div>
  `,
  styles: `
    ul {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 0.5rem;
      padding: 0;
      list-style: none;
      font-family: ui-monospace, monospace;
    }
  `,
})
export class RecoveryCodesComponent {
  readonly codes = input.required<string[]>();
  readonly done = output<void>();
  private readonly toasts = inject(ToastService);
  protected readonly saved = signal(false);

  copy(): void {
    navigator.clipboard.writeText(this.codes().join('\n')).then(
      () => this.toasts.show('Copied. Paste them somewhere safe.'),
      () => this.toasts.show('Could not copy. Write them down instead.'),
    );
  }
}
