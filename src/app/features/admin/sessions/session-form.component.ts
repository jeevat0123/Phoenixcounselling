import {
  ChangeDetectionStrategy,
  Component,
  OnInit,
  inject,
  input,
  output,
  signal,
} from '@angular/core';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';
import { Attendance, SessionInput, SessionMode, TherapySession } from '../core/models';
import { ATTENDANCE_LABELS, MODE_LABELS, practiceMoment, practiceParts } from '../shared/labels';

const HOUR_MS = 3_600_000;
const LONGEST = 600;

/** Book a session, or change one: then only what changed is sent. Times are Indian times. */
@Component({
  selector: 'app-session-form',
  imports: [ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <form [formGroup]="form" (ngSubmit)="submit()">
      @if (problem()) {
        <p class="alert alert-danger" role="alert">{{ problem() }}</p>
      }
      <label class="field">
        <span>Date</span>
        <input class="form-control" type="date" formControlName="date" />
      </label>
      <label class="field">
        <span>Time (India)</span>
        <input class="form-control" type="time" formControlName="time" />
      </label>
      <label class="field">
        <span>Minutes</span>
        <input
          class="form-control"
          type="number"
          inputmode="numeric"
          min="1"
          max="600"
          formControlName="minutes"
        />
      </label>
      <label class="field">
        <span>How</span>
        <select class="form-select" formControlName="mode">
          @for (item of modes; track item[0]) {
            <option [value]="item[0]">{{ item[1] }}</option>
          }
        </select>
      </label>
      <label class="field">
        <span>Attendance</span>
        <select class="form-select" formControlName="attendance">
          @for (item of attendances; track item[0]) {
            <option [value]="item[0]">{{ item[1] }}</option>
          }
        </select>
      </label>
      <button type="submit" class="btn btn-phoenix w-100" [disabled]="busy()">
        {{ submitLabel() }}
      </button>
    </form>
  `,
})
export class SessionFormComponent implements OnInit {
  readonly session = input<TherapySession | null>(null);
  readonly submitLabel = input('Save');
  readonly busy = input(false);
  readonly save = output<SessionInput>();

  protected readonly modes = Object.entries(MODE_LABELS);
  protected readonly attendances = Object.entries(ATTENDANCE_LABELS);
  protected readonly problem = signal('');
  readonly form = inject(FormBuilder).nonNullable.group({
    date: [''],
    time: [''],
    minutes: [50],
    mode: ['in_person' as SessionMode],
    attendance: ['scheduled' as Attendance],
  });
  private initial = this.form.getRawValue();

  ngOnInit(): void {
    const session = this.session();
    if (session) {
      this.form.setValue({
        ...practiceParts(session.starts_at),
        minutes: session.duration_minutes,
        mode: session.mode,
        attendance: session.attendance,
      });
    } else {
      // The next full hour.
      this.form.patchValue(practiceParts(new Date(Math.ceil(Date.now() / HOUR_MS) * HOUR_MS)));
      // India is half an hour off the hour in UTC.
      this.form.patchValue({ time: `${this.form.controls.time.value.slice(0, 2)}:00` });
    }
    this.initial = this.form.getRawValue();
  }

  submit(): void {
    const now = this.form.getRawValue();
    if (!now.date || !now.time) {
      this.problem.set('Choose the date and the time.');
      return;
    }
    if (!Number.isInteger(now.minutes) || now.minutes < 1 || now.minutes > LONGEST) {
      this.problem.set(`Minutes must be a whole number from 1 to ${LONGEST}.`);
      return;
    }
    this.problem.set('');
    if (this.busy()) {
      return;
    }
    const all = !this.session();
    const changed: SessionInput = {};
    if (all || now.date !== this.initial.date || now.time !== this.initial.time) {
      changed.starts_at = practiceMoment(now.date, now.time);
    }
    if (all || now.minutes !== this.initial.minutes) {
      changed.duration_minutes = now.minutes;
    }
    if (all || now.mode !== this.initial.mode) {
      changed.mode = now.mode;
    }
    if (all || now.attendance !== this.initial.attendance) {
      changed.attendance = now.attendance;
    }
    this.save.emit(changed);
  }
}
