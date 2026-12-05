import { ChangeDetectionStrategy, Component } from '@angular/core';
import { RouterLink } from '@angular/router';
import { SERVICES } from '../../features/services/services.data';
import { BookingButtonComponent } from '../../shared/ui/booking-button.component';
import { SITE } from '../config/site.config';
import { ServiceMenuComponent } from './service-menu.component';

@Component({
  selector: 'app-navbar',
  imports: [RouterLink, BookingButtonComponent, ServiceMenuComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './navbar.component.html',
  styleUrl: './navbar.component.css',
})
export class NavbarComponent {
  protected readonly site = SITE;
  protected readonly services = SERVICES;
}
