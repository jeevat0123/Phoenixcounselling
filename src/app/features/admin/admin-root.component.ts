import {
  ChangeDetectionStrategy,
  Component,
  OnDestroy,
  ViewEncapsulation,
  inject,
} from '@angular/core';
import { Meta } from '@angular/platform-browser';
import { RouterOutlet } from '@angular/router';
import { PrivacyService } from './core/privacy.service';
import { ToastHostComponent } from './shared/toast-host.component';

/** The frame of the records area. Its stylesheet gives every screen under it the site's theme. */
@Component({
  selector: 'app-admin-root',
  imports: [RouterOutlet, ToastHostComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  // Not scoped, so that it reaches the screens inside; every rule starts with app-admin-root.
  encapsulation: ViewEncapsulation.None,
  template: `<router-outlet /><app-toast-host />`,
  styleUrl: './admin-root.component.css',
})
export class AdminRootComponent implements OnDestroy {
  private readonly meta = inject(Meta);
  private readonly tags = [
    this.meta.addTag({ name: 'robots', content: 'noindex, nofollow' }),
    this.meta.addTag({ name: 'referrer', content: 'no-referrer' }),
  ];

  constructor() {
    // Created at once so that the tab is blurred when hidden, on every screen.
    inject(PrivacyService);
  }

  ngOnDestroy(): void {
    for (const tag of this.tags) {
      tag?.remove();
    }
  }
}
