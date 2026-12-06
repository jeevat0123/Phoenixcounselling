import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { AuthStore } from '../../core/auth.store';

@Component({
  selector: 'app-today-page',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <h1>Hello, {{ name() }}</h1>
    <p class="card">Today's sessions will appear here. This screen is built in the next step.</p>
  `,
})
export class TodayPageComponent {
  private readonly auth = inject(AuthStore);
  protected readonly name = computed(() => this.auth.me()?.full_name ?? '');
}
