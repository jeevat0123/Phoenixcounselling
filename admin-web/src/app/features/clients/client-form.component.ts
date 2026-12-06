import {
  ChangeDetectionStrategy,
  Component,
  OnInit,
  inject,
  input,
  output,
  signal,
} from '@angular/core';
import {
  AbstractControl,
  FormBuilder,
  ReactiveFormsModule,
  ValidationErrors,
  Validators,
} from '@angular/forms';
import { Client, ClientInput, ClientStatus } from '../../core/models';

const MIN_PHONE_DIGITS = 6;

/** The same rule as the API: digits and spaces, optionally starting with +. */
function phone(control: AbstractControl<string>): ValidationErrors | null {
  const value = control.value.trim();
  if (!value) {
    return null;
  }
  const digits = value.replace(/\s/g, '').length - (value.startsWith('+') ? 1 : 0);
  return /^\+?[0-9 ]+$/.test(value) && digits >= MIN_PHONE_DIGITS ? null : { phone: true };
}

const TEXT_FIELDS = [
  'full_name',
  'phone',
  'preferred_name',
  'email',
  'date_of_birth',
  'gender',
  'guardian_name',
  'guardian_phone',
  'emergency_name',
  'emergency_phone',
  'emergency_relation',
  'referral_source',
  'presenting_concerns',
  'risk_details',
  'ai_consent_scope',
] as const;

const PROBLEMS: Record<string, string> = {
  full_name: 'Enter the name.',
  phone: 'Enter a phone number: digits and spaces, optionally starting with +.',
  guardian_phone: "Check the guardian's phone number.",
  emergency_phone: 'Check the emergency phone number.',
  email: 'Check the email address.',
};

/** Add a client, or edit one: then only what changed is sent. */
@Component({
  selector: 'app-client-form',
  imports: [ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './client-form.component.html',
  styles: `
    fieldset {
      margin: 0 0 1rem;
      padding: 0;
      border: 0;
    }
    legend {
      font-weight: 700;
      margin-bottom: 0.5rem;
    }
  `,
})
export class ClientFormComponent implements OnInit {
  readonly client = input<Client | null>(null);
  readonly submitLabel = input('Save');
  readonly busy = input(false);
  readonly save = output<ClientInput>();

  protected readonly expanded = signal(false);
  protected readonly problems = signal<string[]>([]);

  private readonly builder = inject(FormBuilder).nonNullable;
  readonly form = this.builder.group({
    full_name: ['', [Validators.required, Validators.pattern(/\S/)]],
    phone: ['', [Validators.required, phone]],
    preferred_name: [''],
    email: ['', Validators.pattern(/^\s*[^\s@]+@[^\s@]+\s*$/)],
    date_of_birth: [''],
    gender: [''],
    guardian_name: [''],
    guardian_phone: ['', phone],
    emergency_name: [''],
    emergency_phone: ['', phone],
    emergency_relation: [''],
    referral_source: [''],
    presenting_concerns: [''],
    status: ['active' as ClientStatus],
    risk_flag: [false],
    risk_details: [''],
    tags: [''],
    ai_consent: [false],
    ai_consent_scope: [''],
  });

  private initial = this.form.getRawValue();

  ngOnInit(): void {
    const client = this.client();
    if (client) {
      this.expanded.set(true);
      for (const name of TEXT_FIELDS) {
        this.form.controls[name].setValue(client[name] ?? '');
      }
      this.form.patchValue({
        status: client.status,
        risk_flag: client.risk_flag,
        tags: client.tags.join(', '),
        ai_consent: client.ai_consent,
      });
    }
    this.initial = this.form.getRawValue();
  }

  expand(): void {
    this.expanded.set(true);
  }

  submit(): void {
    const invalid = Object.entries(this.form.controls)
      .filter(([, control]) => control.invalid)
      .map(([name]) => PROBLEMS[name] ?? `Check ${name}.`);
    this.problems.set(invalid);
    if (invalid.length) {
      this.expanded.set(true);
    } else if (!this.busy()) {
      this.save.emit(this.changes());
    }
  }

  /** Every field that differs from what the form started with. */
  private changes(): ClientInput {
    const now = this.form.getRawValue();
    const changed: Record<string, unknown> = {};
    const differs = (name: keyof typeof now) => now[name] !== this.initial[name];
    for (const name of TEXT_FIELDS) {
      if (differs(name)) {
        // An emptied box clears the field.
        changed[name] = now[name].trim() || null;
      }
    }
    for (const name of ['status', 'risk_flag', 'ai_consent'] as const) {
      if (differs(name)) {
        changed[name] = now[name];
      }
    }
    if (differs('tags')) {
      changed['tags'] = now.tags
        .split(',')
        .map((tag) => tag.trim())
        .filter(Boolean);
    }
    return changed as ClientInput;
  }
}
