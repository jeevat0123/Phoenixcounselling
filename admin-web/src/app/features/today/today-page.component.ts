import { DatePipe, NgTemplateOutlet } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  OnInit,
  computed,
  inject,
  signal,
} from '@angular/core';
import { RouterLink } from '@angular/router';
import { errorMessage } from '../../core/api-error';
import { ApiService } from '../../core/api.service';
import { AuthStore } from '../../core/auth.store';
import { Today } from '../../core/models';
import { ATTENDANCE_LABELS, MODE_LABELS, PRACTICE_ZONE } from '../../shared/labels';

export function greeting(at: Date): string {
  const hour = Number(
    new Intl.DateTimeFormat('en-GB', {
      hour: '2-digit',
      hourCycle: 'h23',
      timeZone: 'Asia/Kolkata',
    }).format(at),
  );
  if (hour < 12) {
    return 'Good morning';
  }
  return hour < 17 ? 'Good afternoon' : 'Good evening';
}

@Component({
  selector: 'app-today-page',
  imports: [DatePipe, NgTemplateOutlet, RouterLink],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './today-page.component.html',
  styleUrl: './today-page.component.css',
})
export class TodayPageComponent implements OnInit {
  private readonly api = inject(ApiService);
  private readonly auth = inject(AuthStore);

  protected readonly hello = greeting(new Date());
  protected readonly name = computed(() => this.auth.me()?.full_name ?? '');
  protected readonly modes = MODE_LABELS;
  protected readonly attendance = ATTENDANCE_LABELS;
  protected readonly zone = PRACTICE_ZONE;
  protected readonly data = signal<Today | null>(null);
  protected readonly error = signal('');
  protected readonly nothingToDo = computed(() => {
    const data = this.data();
    return !!data && !(data.drafts.total || data.flagged.total || data.follow_ups.total);
  });

  ngOnInit(): void {
    this.load();
  }

  load(): void {
    this.error.set('');
    this.api.today().subscribe({
      next: (data) => this.data.set(data),
      error: (failure: unknown) => this.error.set(errorMessage(failure)),
    });
  }
}
