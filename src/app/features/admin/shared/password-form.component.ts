import { ChangeDetectionStrategy, Component, inject, input, output, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { errorMessage } from '../core/api-error';
import { ApiService } from '../core/api.service';

export const MIN_PASSWORD = 12;

@Component({
  selector: 'app-password-form',
  imports: [ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <form [formGroup]="form" (ngSubmit)="save()">
      @if (error()) {
        <p class="alert alert-danger" role="alert">{{ error() }}</p>
      }
      <label class="field">
        <span>{{ currentLabel() }}</span>
        <input
          class="form-control"
          type="password"
          formControlName="current"
          autocomplete="current-password"
        />
      </label>
      <label class="field">
        <span>New password (at least {{ minimum }} characters)</span>
        <input
          class="form-control"
          type="password"
          formControlName="next"
          autocomplete="new-password"
        />
      </label>
      <label class="field">
        <span>New password again</span>
        <input
          class="form-control"
          type="password"
          formControlName="again"
          autocomplete="new-password"
        />
      </label>
      <button type="submit" class="btn btn-phoenix w-100" [disabled]="busy()">
        Change password
      </button>
    </form>
  `,
})
export class PasswordFormComponent {
  readonly currentLabel = input('Current password');
  readonly changed = output<void>();

  private readonly api = inject(ApiService);
  protected readonly minimum = MIN_PASSWORD;
  protected readonly busy = signal(false);
  protected readonly error = signal('');
  readonly form = inject(FormBuilder).nonNullable.group({
    current: ['', Validators.required],
    next: ['', Validators.required],
    again: ['', Validators.required],
  });

  save(): void {
    const { current, next, again } = this.form.getRawValue();
    const problem = this.problem(next, again);
    this.error.set(problem);
    if (problem || this.busy()) {
      return;
    }
    this.busy.set(true);
    this.api.changePassword(current, next).subscribe({
      next: () => {
        this.busy.set(false);
        this.form.reset();
        this.changed.emit();
      },
      error: (failure: unknown) => {
        this.busy.set(false);
        this.error.set(errorMessage(failure));
      },
    });
  }

  private problem(next: string, again: string): string {
    if (this.form.invalid) {
      return 'Fill in all three boxes.';
    }
    if (next.length < MIN_PASSWORD) {
      return `The new password needs at least ${MIN_PASSWORD} characters.`;
    }
    return next === again ? '' : 'The two new passwords do not match.';
  }
}
