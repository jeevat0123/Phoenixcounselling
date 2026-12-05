import { ChangeDetectionStrategy, Component, afterNextRender, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { SITE } from '../../core/config/site.config';
import { ScriptLoaderService } from '../../core/services/script-loader.service';
import { BookingButtonComponent } from '../../shared/ui/booking-button.component';
import { FaqListComponent } from '../../shared/ui/faq-list.component';
import { HOME_FAQS, HIGHLIGHTS, OFFERINGS, PROCESS_STEPS, STATS } from './home.data';

@Component({
  selector: 'app-home-page',
  imports: [RouterLink, BookingButtonComponent, FaqListComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './home-page.component.html',
  styleUrl: './home-page.component.css',
})
export class HomePageComponent {
  protected readonly site = SITE;
  protected readonly highlights = HIGHLIGHTS;
  protected readonly stats = STATS;
  protected readonly steps = PROCESS_STEPS;
  protected readonly offerings = OFFERINGS;
  protected readonly faqs = HOME_FAQS;

  constructor() {
    const loader = inject(ScriptLoaderService);
    // Client reviews widget. It watches the page, so loading it once is enough.
    afterNextRender(() => {
      loader
        .loadScript('https://static.elfsight.com/platform/platform.js', {
          'data-use-service-core': '',
        })
        .catch((error: unknown) => console.warn(error));
    });
  }
}
