import { ChangeDetectionStrategy, Component, input } from '@angular/core';
import { BookingButtonComponent } from '../../shared/ui/booking-button.component';
import { FaqListComponent } from '../../shared/ui/faq-list.component';
import { PageBannerComponent } from '../../shared/ui/page-banner.component';
import { BenefitListComponent } from './benefit-list.component';
import { ServiceContent } from './service.model';

@Component({
  selector: 'app-service-page',
  imports: [PageBannerComponent, BenefitListComponent, BookingButtonComponent, FaqListComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './service-page.component.html',
  styleUrl: './service-page.component.css',
})
export class ServicePageComponent {
  /** Bound from the route data. */
  readonly service = input.required<ServiceContent>();
}
