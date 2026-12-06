import { Routes } from '@angular/router';
import { SITE } from './core/config/site.config';
import { PublicLayoutComponent } from './core/layout/public-layout.component';
import { ADMIN_MOUNT } from './features/admin/admin.mount';
import { SERVICE_ROUTES } from './features/services/services.routes';

export const routes: Routes = [
  ...ADMIN_MOUNT,
  {
    path: '',
    component: PublicLayoutComponent,
    children: [
      {
        path: '',
        title: SITE.defaultTitle,
        loadComponent: () =>
          import('./features/home/home-page.component').then((m) => m.HomePageComponent),
      },
      {
        path: 'about',
        title: 'About Uma Maheswari - Phoenix',
        data: {
          description:
            'Uma Maheswari is a Certified Psychological Counselor and Cognitive Hypnotic Psychotherapist based in Chennai.',
        },
        loadComponent: () =>
          import('./features/about/about-page.component').then((m) => m.AboutPageComponent),
      },
      { path: 'services', children: SERVICE_ROUTES },
      {
        path: '**',
        title: 'Page not found - Phoenix',
        loadComponent: () =>
          import('./features/not-found/not-found-page.component').then(
            (m) => m.NotFoundPageComponent,
          ),
      },
    ],
  },
];
