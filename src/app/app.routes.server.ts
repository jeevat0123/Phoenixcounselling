import { RenderMode, ServerRoute } from '@angular/ssr';
import { SERVICES } from './features/services/services.data';

/** Every page is rendered to static HTML at build time; no Node server is needed to host it. */
export const serverRoutes: ServerRoute[] = [
  { path: '', renderMode: RenderMode.Prerender },
  { path: 'about', renderMode: RenderMode.Prerender },
  ...SERVICES.map((service): ServerRoute => ({
    path: `services/${service.slug}`,
    renderMode: RenderMode.Prerender,
  })),
  { path: '**', renderMode: RenderMode.Client },
];
