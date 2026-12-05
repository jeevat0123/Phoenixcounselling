import { DOCUMENT, Injectable, inject } from '@angular/core';

/** Loads third-party scripts and stylesheets on demand, once each. Browser only. */
@Injectable({ providedIn: 'root' })
export class ScriptLoaderService {
  private readonly document = inject(DOCUMENT);
  private readonly scripts = new Map<string, Promise<void>>();

  loadScript(src: string, attributes: Record<string, string> = {}): Promise<void> {
    let pending = this.scripts.get(src);
    if (!pending) {
      pending = new Promise<void>((resolve, reject) => {
        const script = this.document.createElement('script');
        script.src = src;
        script.async = true;
        Object.entries(attributes).forEach(([name, value]) => script.setAttribute(name, value));
        script.onload = () => resolve();
        script.onerror = () => {
          // Forget the failure so that a later attempt can retry.
          this.scripts.delete(src);
          script.remove();
          reject(new Error(`Could not load ${src}`));
        };
        this.document.body.appendChild(script);
      });
      this.scripts.set(src, pending);
    }
    return pending;
  }

  loadStyle(href: string): void {
    if (this.document.querySelector(`link[href="${href}"]`)) {
      return;
    }
    const link = this.document.createElement('link');
    link.rel = 'stylesheet';
    link.href = href;
    this.document.head.appendChild(link);
  }
}
