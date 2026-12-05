import { Routes } from '@angular/router';
import { SERVICES } from './services.data';

const firstSentence = (text: string): string => text.split(/(?<=\.)\s/)[0];

export const SERVICE_ROUTES: Routes = SERVICES.map((service) => ({
  path: service.slug,
  title: `${service.title} in Chennai - Phoenix`,
  data: { service, description: firstSentence(service.intro) },
  loadComponent: () => import('./service-page.component').then((m) => m.ServicePageComponent),
}));
